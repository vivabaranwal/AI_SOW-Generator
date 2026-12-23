"""Google Chat bot webhook.

Google Chat posts every bot event to this endpoint (exposed publicly via the
ngrok tunnel). Engineers type a command with a transcript in a Chat room and the
generated, fact-checked SOW is returned as a card in the same thread.

Timing note: Chat drops the connection if a webhook takes longer than ~30
seconds, and the RAG + extraction + validation pipeline routinely takes 20-60s.
So the webhook acknowledges immediately and the finished SOW is posted back
asynchronously via the Chat REST API. Without that, Chat shows "not responding"
and retries the request, re-running the whole pipeline several times.
"""

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.core import config
from app.core.config import GOOGLE_CHAT_ASYNC, GOOGLE_CHAT_SA_KEY
from app.core.security import limiter
from app.services.chat_service import (
    HELP_TEXT,
    ChatAuthError,
    build_sow_card,
    build_text_response,
    parse_command,
    post_message_to_space,
    verify_chat_request,
)
from app.services.sow_service import (
    MAX_TRANSCRIPT_CHARS,
    MIN_TRANSCRIPT_CHARS,
    QuotaExceededError,
    ServiceConfigurationError,
    generate_sow,
)

logger = logging.getLogger(__name__)


def require_chat_enabled() -> None:
    """Hide the webhook completely unless CHAT_BOT_ENABLED=true."""
    if not config.CHAT_BOT_ENABLED:
        raise HTTPException(status_code=404, detail="Not Found")


router = APIRouter(tags=["google-chat"], dependencies=[Depends(require_chat_enabled)])


def _generate_and_post(transcript: str, space_name: str, thread_name: str | None) -> None:
    """Run the pipeline and post the result back into the Chat thread.

    Runs after the webhook has already responded, so every failure has to be
    reported into the thread itself — there is no HTTP response left to use.
    """
    try:
        result = generate_sow(transcript)
        message = build_sow_card(
            sow=result["data"],
            validation_passed=result["validation_passed"],
            validation_notes=result["validation_notes"],
            validation_issues=result["validation_issues"],
            validation_skipped=result["validation_skipped"],
        )
    except QuotaExceededError as exc:
        logger.warning("Async SOW generation hit the Gemini quota")
        message = build_text_response(f"🚦 {exc}")
    except ServiceConfigurationError as exc:
        message = build_text_response(str(exc))
    except Exception:
        logger.exception("Async SOW generation failed")
        message = build_text_response("Sorry — SOW generation failed. Please try again.")

    post_message_to_space(space_name, message, thread_name)


@router.post("/chat")
@limiter.limit(lambda: config.RATE_LIMIT_CHAT)
async def google_chat_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    authorization: str | None = Header(default=None),
):
    """Handle an inbound Google Chat event.

    Returns HTTP 200 with a Chat-renderable body for all legitimate events:
    Chat shows nothing useful to the user on a non-200, so operational errors
    are reported as chat messages rather than status codes.
    """
    try:
        # Fetches Google's certificates, so keep it off the event loop.
        await run_in_threadpool(verify_chat_request, authorization)
    except ChatAuthError as exc:
        logger.warning("Rejected unverified Google Chat request: %s", exc)
        # 401, not a chat reply: an unverified caller is not a real Chat user,
        # so there is no thread that deserves a rendered response.
        raise HTTPException(status_code=401, detail="Unauthorized") from exc

    try:
        event = await request.json()
    except Exception:
        event = None
    if not isinstance(event, dict):
        return build_text_response("Could not read that request.")

    event_type = event.get("type")

    # Fired when the bot is added to a space or DM.
    if event_type == "ADDED_TO_SPACE":
        return build_text_response(HELP_TEXT)

    if event_type == "REMOVED_FROM_SPACE":
        return {}

    if event_type != "MESSAGE":
        return build_text_response(HELP_TEXT)

    message = event.get("message") or {}
    # argumentText already has the bot @mention stripped by Chat; text is the
    # raw fallback when the bot is invoked without a mention (e.g. in a DM).
    raw_text = message.get("argumentText") or message.get("text") or ""

    transcript = parse_command(raw_text)

    if not transcript or transcript.lower() in {"help", "/help"}:
        return build_text_response(HELP_TEXT)

    if len(transcript) < MIN_TRANSCRIPT_CHARS:
        return build_text_response(
            f"That transcript is only {len(transcript)} characters. "
            f"Please paste at least {MIN_TRANSCRIPT_CHARS} characters so I have enough to work with."
        )

    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        return build_text_response(
            f"That transcript is {len(transcript):,} characters, over the "
            f"{MAX_TRANSCRIPT_CHARS:,} limit. Please trim it and try again."
        )

    space_name = (event.get("space") or {}).get("name")
    thread_name = (message.get("thread") or {}).get("name")

    # Preferred path: acknowledge now, deliver the SOW when it is ready.
    if GOOGLE_CHAT_ASYNC and GOOGLE_CHAT_SA_KEY and space_name:
        background_tasks.add_task(_generate_and_post, transcript, space_name, thread_name)
        return build_text_response(
            "Generating your SOW and fact-checking it against past Brainvire "
            "projects — this takes about 30 seconds. I'll post it here shortly."
        )

    # Fallback: generate inline. Works, but Chat may time out and retry on
    # slower runs, so the async path above is strongly preferred.
    logger.warning(
        "Running SOW generation synchronously — Chat may time out. "
        "Set GOOGLE_CHAT_SA_KEY to enable async delivery."
    )
    try:
        result = await run_in_threadpool(generate_sow, transcript)
    except (QuotaExceededError, ServiceConfigurationError) as exc:
        return build_text_response(str(exc))
    except Exception:
        logger.exception("SOW generation failed for Google Chat request")
        return build_text_response("Sorry — SOW generation failed. Please try again.")

    return build_sow_card(
        sow=result["data"],
        validation_passed=result["validation_passed"],
        validation_notes=result["validation_notes"],
        validation_issues=result["validation_issues"],
        validation_skipped=result["validation_skipped"],
    )
