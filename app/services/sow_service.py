"""Single entry point for running the SOW pipeline.

Both the REST API (used by the Streamlit frontend) and the Google Chat webhook
call through here, so validation rules and result shape stay identical across
both surfaces.
"""

from __future__ import annotations

import logging
from typing import Any

from app.graph.workflow import sow_app

logger = logging.getLogger(__name__)

MIN_TRANSCRIPT_CHARS = 50
MAX_TRANSCRIPT_CHARS = 10_000


class QuotaExceededError(Exception):
    """Raised when the Gemini API rejects a call for quota reasons.

    Separated from generic failures because it is not a bug and the user
    action is different: wait for the quota window, or enable billing.
    """


def _is_quota_error(exc: Exception) -> bool:
    text = str(exc)
    return "RESOURCE_EXHAUSTED" in text or "429" in text


def generate_sow(transcript: str) -> dict[str, Any]:
    """Run the LangGraph pipeline and return a normalized result dict."""
    try:
        result = sow_app.invoke({"raw_transcript": transcript})
    except Exception as exc:
        if _is_quota_error(exc):
            logger.warning("Gemini quota exhausted")
            raise QuotaExceededError(
                "The Gemini API daily quota has been reached. The free tier allows "
                "a limited number of requests per day, and each SOW uses two calls "
                "(extraction plus validation). Wait for the quota to reset, or "
                "enable billing in Google AI Studio."
            ) from exc
        raise

    return {
        "data": result.get("extracted_json"),
        "retrieved_context": result.get("retrieved_context"),
        "validation_passed": result.get("validation_passed"),
        "validation_notes": result.get("validation_notes"),
        "validation_issues": result.get("validation_issues") or [],
        "validation_skipped": bool(result.get("validation_skipped")),
    }
