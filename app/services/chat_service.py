"""Google Chat bot integration.

Renders a generated SOW as a Google Chat card, and verifies that inbound webhook
requests genuinely originate from Google Chat.

Google Chat delivers every bot interaction as an HTTP POST to a configured
endpoint (here, the ngrok tunnel). The request carries a bearer JWT signed by
Google; verifying it prevents anyone who discovers the public ngrok URL from
driving the bot and burning API quota.
"""

from __future__ import annotations

import html
import logging
import os
from typing import Any

from app.core.config import (
    GOOGLE_CHAT_AUDIENCE,
    GOOGLE_CHAT_SA_KEY,
    GOOGLE_CHAT_VERIFY,
)

logger = logging.getLogger(__name__)

CHAT_SCOPE = "https://www.googleapis.com/auth/chat.bot"

# Google signs Chat bot request tokens with this service account.
CHAT_ISSUER = "chat@system.gserviceaccount.com"
CERT_URL = "https://www.googleapis.com/service_accounts/v1/metadata/x509/chat@system.gserviceaccount.com"

# Chat card text fields render a limited HTML-ish subset; long SOW sections are
# truncated so a card never exceeds Chat's payload limits.
MAX_ITEMS_PER_SECTION = 8
MAX_FIELD_CHARS = 700


class ChatAuthError(Exception):
    """Raised when an inbound Google Chat request fails verification."""


def verify_chat_request(authorization_header: str | None) -> None:
    """Verify the bearer JWT Google Chat attaches to every bot request.

    Raises ChatAuthError if the token is missing, malformed, or not issued by
    Google Chat for this bot. Verification can be disabled for local testing by
    setting GOOGLE_CHAT_VERIFY=false, which is why that flag is logged loudly.
    """
    if not GOOGLE_CHAT_VERIFY:
        logger.warning(
            "GOOGLE_CHAT_VERIFY=false — inbound Chat requests are NOT authenticated. "
            "Use only for local testing."
        )
        return

    if not authorization_header or not authorization_header.startswith("Bearer "):
        raise ChatAuthError("Missing bearer token on Google Chat request.")

    token = authorization_header.split(" ", 1)[1].strip()

    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token
    except ImportError as exc:  # pragma: no cover - dependency is pinned
        raise ChatAuthError(f"google-auth is required to verify Chat requests: {exc}") from exc

    if not GOOGLE_CHAT_AUDIENCE:
        raise ChatAuthError(
            "GOOGLE_CHAT_AUDIENCE is not set. Set it to the bot's Project Number "
            "from Google Cloud Console, or set GOOGLE_CHAT_VERIFY=false for local testing."
        )

    try:
        claims = id_token.verify_token(
            token,
            google_requests.Request(),
            audience=GOOGLE_CHAT_AUDIENCE,
            certs_url=CERT_URL,
        )
    except Exception as exc:
        raise ChatAuthError(f"Chat token verification failed: {exc}") from exc

    if claims.get("iss") != CHAT_ISSUER:
        raise ChatAuthError(f"Unexpected token issuer: {claims.get('iss')!r}")


# ── Command parsing ───────────────────────────────────────────────────────────

def parse_command(message_text: str, bot_name: str = "") -> str:
    """Strip the bot @mention and the slash command, returning the transcript.

    Engineers invoke the bot as either:
        @SOW Bot /sow <transcript>
        /sow <transcript>
    """
    text = (message_text or "").strip()

    # Google Chat prefixes the display name of the bot when mentioned in a room.
    if bot_name and text.startswith(bot_name):
        text = text[len(bot_name):].strip()

    # Remove a leading slash command, whatever it was named.
    if text.startswith("/"):
        parts = text.split(None, 1)
        text = parts[1].strip() if len(parts) > 1 else ""

    return text.strip()


# ── Card rendering ────────────────────────────────────────────────────────────

def _truncate(text: str, limit: int = MAX_FIELD_CHARS) -> str:
    text = (text or "").strip()
    text = text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
    # Chat cards render a subset of HTML, and this text comes from the model.
    return html.escape(text, quote=False)


def _bullet_widget(items: list, label: str) -> dict | None:
    """Render a list section as a single text widget, or None if empty."""
    if not items:
        return None
    shown = [str(i) for i in items[:MAX_ITEMS_PER_SECTION]]
    body = "<br>".join(f"• {_truncate(i, 200)}" for i in shown)
    if len(items) > MAX_ITEMS_PER_SECTION:
        body += f"<br><i>…and {len(items) - MAX_ITEMS_PER_SECTION} more</i>"
    return {"decoratedText": {"topLabel": label, "text": body, "wrapText": True}}


def build_sow_card(
    sow: dict,
    validation_passed: bool | None,
    validation_notes: str | None,
    validation_issues: list | None = None,
    validation_skipped: bool = False,
) -> dict:
    """Build the Google Chat card response for a generated SOW."""
    sow = sow or {}

    # The validation banner is the first thing an engineer sees, so a SOW that
    # failed fact-checking can never be mistaken for an approved one.
    if validation_skipped:
        banner = "⚠️ <b>NOT FACT-CHECKED</b> — the validator failed to run. Review manually."
    elif validation_passed:
        banner = "✅ <b>Validated</b> — no critical grounding issues found."
    else:
        banner = "🛑 <b>VALIDATION FAILED</b> — this SOW contains unverified claims. Do not send to the client."

    widgets: list[dict] = [
        {"decoratedText": {"text": banner, "wrapText": True}},
        {
            "decoratedText": {
                "topLabel": "Domain",
                "text": _truncate(str(sow.get("domain", "N/A")), 200),
                "wrapText": True,
            }
        },
        {
            "decoratedText": {
                "topLabel": "Background",
                "text": _truncate(str(sow.get("project_background", "N/A"))),
                "wrapText": True,
            }
        },
    ]

    phases = sow.get("phases") or []
    if phases:
        phase_lines = []
        for p in phases[:MAX_ITEMS_PER_SECTION]:
            if isinstance(p, dict):
                phase_lines.append(
                    f"• <b>{_truncate(str(p.get('phase_name', 'Phase')), 200)}</b> "
                    f"({_truncate(str(p.get('estimated_duration', 'TBD')), 100)})<br>"
                    f"{_truncate(str(p.get('description', '')), 220)}"
                )
        if phase_lines:
            widgets.append(
                {
                    "decoratedText": {
                        "topLabel": "Implementation Phases",
                        "text": "<br>".join(phase_lines),
                        "wrapText": True,
                    }
                }
            )

    for label, key in [
        ("Deliverables", "deliverables"),
        ("Tech Stack", "tech_stack"),
        ("Team Structure", "team_structure"),
        ("Assumptions", "assumptions"),
        ("Dependencies", "dependencies"),
        ("Risks", "risks"),
        ("Out of Scope", "out_of_scope"),
    ]:
        widget = _bullet_widget(sow.get(key) or [], label)
        if widget:
            widgets.append(widget)

    sections = [{"widgets": widgets}]

    # Surface the validator's findings as their own collapsible section.
    if validation_notes:
        issue_count = len(validation_issues or [])
        sections.append(
            {
                "header": f"Validator Report ({issue_count} issue{'s' if issue_count != 1 else ''})",
                "collapsible": True,
                "uncollapsibleWidgetsCount": 0,
                "widgets": [
                    {
                        "textParagraph": {
                            "text": _truncate(
                                str(validation_notes).replace("\n", "<br>"), 2000
                            )
                        }
                    }
                ],
            }
        )

    return {
        "cardsV2": [
            {
                "cardId": "sow-card",
                "card": {
                    "header": {
                        "title": _truncate(str(sow.get("project_name", "Statement of Work")), 120),
                        "subtitle": "Brainvire AI SOW Generator",
                        "imageType": "CIRCLE",
                    },
                    "sections": sections,
                },
            }
        ]
    }


def build_text_response(text: str) -> dict[str, Any]:
    """Plain text Chat reply (used for help, errors, and empty input)."""
    return {"text": text}


def post_message_to_space(space_name: str, message: dict, thread_name: str | None = None) -> bool:
    """Post a message into a Chat space via the REST API.

    Used to deliver a SOW after the webhook has already returned, since
    generation takes longer than Chat's ~30 second request timeout.

    Returns True on success. Requires GOOGLE_CHAT_SA_KEY to point at a service
    account JSON key with the chat.bot scope.
    """
    if not GOOGLE_CHAT_SA_KEY:
        logger.error(
            "Cannot post async reply: GOOGLE_CHAT_SA_KEY is not set. "
            "See docs/GOOGLE_CHAT_SETUP.md for how to create the service account key."
        )
        return False

    if not os.path.exists(GOOGLE_CHAT_SA_KEY):
        logger.error("Service account key file not found: %s", GOOGLE_CHAT_SA_KEY)
        return False

    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build

        credentials = service_account.Credentials.from_service_account_file(
            GOOGLE_CHAT_SA_KEY, scopes=[CHAT_SCOPE]
        )
        chat = build("chat", "v1", credentials=credentials, cache_discovery=False)

        body = dict(message)
        if thread_name:
            body["thread"] = {"name": thread_name}

        request = chat.spaces().messages().create(
            parent=space_name,
            body=body,
            # Keep the reply in the thread the request came from.
            messageReplyOption="REPLY_MESSAGE_FALLBACK_TO_NEW_THREAD",
        )
        request.execute()
        logger.info("Posted async SOW reply to %s", space_name)
        return True

    except Exception:
        logger.exception("Failed to post async reply to %s", space_name)
        return False


HELP_TEXT = (
    "*Brainvire AI SOW Generator*\n\n"
    "Send a client meeting transcript and I'll generate a fact-checked "
    "Statement of Work in this thread.\n\n"
    "*Usage*\n"
    "`/sow <paste the full transcript here>`\n\n"
    "Or just @mention me with the transcript.\n\n"
    "Every SOW is checked by a validator agent against the original transcript "
    "and Brainvire's past projects. If it can't be grounded, I'll tell you."
)
