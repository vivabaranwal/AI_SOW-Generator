"""REST API for SOW generation (consumed by the Streamlit frontend)."""

# No `from __future__ import annotations` here: slowapi wraps the endpoints, and
# FastAPI must be able to read their real parameter types.
import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from app.core import config
from app.core.schema import SOWDocument
from app.core.security import limiter
from app.services.document_service import generate_docx_sow
from app.services.sow_service import (
    MAX_TRANSCRIPT_CHARS,
    MIN_TRANSCRIPT_CHARS,
    QuotaExceededError,
    ServiceConfigurationError,
    generate_sow,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["sow"])

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class TranscriptRequest(BaseModel):
    # The exact limits are checked below, after trimming, with friendlier text.
    transcript: str = Field(
        ..., max_length=2 * MAX_TRANSCRIPT_CHARS, description="Raw client meeting transcript."
    )


# Plain `def`: the pipeline blocks for up to a minute or more, so it has to run
# in a worker thread or it would stall the health check the host relies on.
@router.post("/generate-sow")
@limiter.limit(lambda: config.RATE_LIMIT_GENERATE)
@limiter.limit(lambda: config.RATE_LIMIT_GENERATE_GLOBAL, key_func=lambda: "everyone")
def generate_sow_endpoint(request: Request, payload: TranscriptRequest):
    transcript = payload.transcript.strip()

    if not transcript:
        raise HTTPException(status_code=400, detail="Transcript cannot be empty")
    if len(transcript) < MIN_TRANSCRIPT_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Transcript must be at least {MIN_TRANSCRIPT_CHARS} characters.",
        )
    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Transcript must be under {MAX_TRANSCRIPT_CHARS:,} characters.",
        )

    try:
        result = generate_sow(transcript)
    except QuotaExceededError as exc:
        # 429 rather than 500: this is a rate limit, not a server fault.
        return JSONResponse(
            status_code=429, content={"detail": str(exc), "code": "quota_exceeded"}
        )
    except ServiceConfigurationError as exc:
        return JSONResponse(
            status_code=503, content={"detail": str(exc), "code": "not_configured"}
        )
    except Exception as exc:
        logger.exception("Pipeline execution failed")
        raise HTTPException(
            status_code=500, detail="SOW generation failed. Please try again."
        ) from exc

    return {
        "status": "success",
        "data": result["data"],
        "validation_passed": result["validation_passed"],
        "validation_notes": result["validation_notes"],
        "validation_issues": result["validation_issues"],
        "validation_skipped": result["validation_skipped"],
    }


@router.post("/sow-docx", response_class=Response)
@limiter.limit(lambda: config.RATE_LIMIT_DOCX)
def sow_docx_endpoint(request: Request, payload: SOWDocument):
    """Render a SOW (the `data` object from /generate-sow) as a Word file."""
    return Response(
        content=generate_docx_sow(payload.model_dump()),
        media_type=DOCX_MIME,
        headers={"Content-Disposition": 'attachment; filename="statement-of-work.docx"'},
    )
