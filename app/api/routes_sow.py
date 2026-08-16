"""REST API for SOW generation (consumed by the Streamlit frontend)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.sow_service import (
    MAX_TRANSCRIPT_CHARS,
    MIN_TRANSCRIPT_CHARS,
    QuotaExceededError,
    generate_sow,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["sow"])


class TranscriptRequest(BaseModel):
    transcript: str = Field(..., description="Raw client meeting transcript.")


@router.post("/generate-sow")
async def generate_sow_endpoint(request: TranscriptRequest):
    transcript = request.transcript.strip()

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
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Pipeline execution failed")
        raise HTTPException(
            status_code=500, detail=f"Pipeline execution failed: {exc}"
        ) from exc

    return {
        "status": "success",
        "data": result["data"],
        "validation_passed": result["validation_passed"],
        "validation_notes": result["validation_notes"],
        "validation_issues": result["validation_issues"],
        "validation_skipped": result["validation_skipped"],
    }
