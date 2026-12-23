"""Single entry point for running the SOW pipeline.

Both the REST API (used by the Streamlit frontend) and the Google Chat webhook
call through here, so validation rules and result shape stay identical across
both surfaces.
"""

from __future__ import annotations

import logging
from typing import Any

from app.core import config
from app.graph.workflow import sow_app
from app.services.model_service import active_model, is_model_not_found, switch_to_fallback

logger = logging.getLogger(__name__)

MIN_TRANSCRIPT_CHARS = 50
MAX_TRANSCRIPT_CHARS = 10_000


class QuotaExceededError(Exception):
    """Raised when the Gemini API rejects a call for quota reasons.

    Separated from generic failures because it is not a bug and the user
    action is different: wait for the quota window, or enable billing.
    """


class ServiceConfigurationError(Exception):
    """The server is missing or has a wrong setting; the message is user-safe."""


def is_quota_error(exc: Exception) -> bool:
    text = str(exc)
    return "RESOURCE_EXHAUSTED" in text or "429" in text


def _run_pipeline(transcript: str) -> dict[str, Any]:
    try:
        return sow_app.invoke({"raw_transcript": transcript})
    except Exception as exc:
        if is_model_not_found(exc) and switch_to_fallback():
            return sow_app.invoke({"raw_transcript": transcript})
        raise


def generate_sow(transcript: str) -> dict[str, Any]:
    """Run the LangGraph pipeline and return a normalized result dict."""
    if not config.GEMINI_API_KEY:
        raise ServiceConfigurationError(
            "The server has no GEMINI_API_KEY, so it cannot generate a SOW yet. "
            "Add the key to the API service's environment variables."
        )

    try:
        result = _run_pipeline(transcript)
    except Exception as exc:
        if is_quota_error(exc):
            logger.warning("Gemini quota exhausted")
            raise QuotaExceededError(
                "The Gemini API quota has been reached. The free tier allows a limited "
                "number of requests per minute and per day, and each SOW uses two calls "
                "(extraction plus validation). Try again in a minute; if it still fails, "
                "the daily quota is used up and resets at midnight Pacific time."
            ) from exc
        if is_model_not_found(exc):
            raise ServiceConfigurationError(
                f"The Gemini model '{active_model()}' is not available. "
                "Set GEMINI_MODEL on the API service to a current model."
            ) from exc
        if "API_KEY_INVALID" in str(exc) or "PERMISSION_DENIED" in str(exc):
            raise ServiceConfigurationError(
                "Gemini rejected the server's GEMINI_API_KEY. Check the key on the API service."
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
