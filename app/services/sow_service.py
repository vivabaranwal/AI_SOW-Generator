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


def generate_sow(transcript: str) -> dict[str, Any]:
    """Run the LangGraph pipeline and return a normalized result dict."""
    result = sow_app.invoke({"raw_transcript": transcript})

    return {
        "data": result.get("extracted_json"),
        "retrieved_context": result.get("retrieved_context"),
        "validation_passed": result.get("validation_passed"),
        "validation_notes": result.get("validation_notes"),
        "validation_issues": result.get("validation_issues") or [],
        "validation_skipped": bool(result.get("validation_skipped")),
    }
