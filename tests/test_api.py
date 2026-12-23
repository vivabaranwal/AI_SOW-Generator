"""Tests for the FastAPI surfaces (REST + Google Chat webhook).

The pipeline itself is mocked: these tests cover routing, validation of input,
and error handling, not model quality.
"""

import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("ENABLE_NGROK", "false")
os.environ.setdefault("GOOGLE_CHAT_VERIFY", "false")
os.environ.setdefault("CHAT_BOT_ENABLED", "true")

from app.main import app  # noqa: E402

VALID_TRANSCRIPT = "We need a Shopify Plus store with a B2B dealer portal. " * 3

PIPELINE_RESULT = {
    "data": {"project_name": "Dealer Portal", "domain": "eCommerce"},
    "retrieved_context": "Past project context",
    "validation_passed": True,
    "validation_notes": "All grounded.",
    "validation_issues": [],
    "validation_skipped": False,
}


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


# ── REST endpoint ─────────────────────────────────────────────────────────────

def test_generate_sow_success(client):
    with patch("app.api.routes_sow.generate_sow", return_value=PIPELINE_RESULT):
        res = client.post("/api/generate-sow", json={"transcript": VALID_TRANSCRIPT})

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "success"
    assert body["validation_passed"] is True
    assert "validation_issues" in body


def test_generate_sow_rejects_empty(client):
    res = client.post("/api/generate-sow", json={"transcript": "   "})
    assert res.status_code == 400


def test_generate_sow_rejects_too_short(client):
    res = client.post("/api/generate-sow", json={"transcript": "too short"})
    assert res.status_code == 400


def test_generate_sow_rejects_too_long(client):
    res = client.post("/api/generate-sow", json={"transcript": "x" * 10_001})
    assert res.status_code == 400


def test_generate_sow_reports_pipeline_failure(client):
    with patch("app.api.routes_sow.generate_sow", side_effect=RuntimeError("boom")):
        res = client.post("/api/generate-sow", json={"transcript": VALID_TRANSCRIPT})
    assert res.status_code == 500


# ── Google Chat webhook ───────────────────────────────────────────────────────

def test_chat_added_to_space_returns_help(client):
    res = client.post("/chat", json={"type": "ADDED_TO_SPACE"})
    assert res.status_code == 200
    assert "SOW" in res.json()["text"]


def test_chat_help_command(client):
    res = client.post("/chat", json={"type": "MESSAGE", "message": {"argumentText": "help"}})
    assert res.status_code == 200
    assert "Usage" in res.json()["text"]


def test_chat_generates_card(client):
    with patch("app.api.routes_chat.generate_sow", return_value=PIPELINE_RESULT):
        res = client.post(
            "/chat",
            json={"type": "MESSAGE", "message": {"argumentText": f"/sow {VALID_TRANSCRIPT}"}},
        )
    assert res.status_code == 200
    assert "cardsV2" in res.json()


def test_chat_rejects_short_transcript(client):
    res = client.post(
        "/chat", json={"type": "MESSAGE", "message": {"argumentText": "/sow hi"}}
    )
    assert res.status_code == 200
    assert "at least" in res.json()["text"]


def test_chat_acks_immediately_when_async_enabled(client):
    """Chat times out at ~30s, so the webhook must ack before generating."""
    with patch("app.api.routes_chat.GOOGLE_CHAT_ASYNC", True), patch(
        "app.api.routes_chat.GOOGLE_CHAT_SA_KEY", "/fake/key.json"
    ), patch("app.api.routes_chat.generate_sow", return_value=PIPELINE_RESULT), patch(
        "app.api.routes_chat.post_message_to_space", return_value=True
    ) as post:
        res = client.post(
            "/chat",
            json={
                "type": "MESSAGE",
                "message": {"argumentText": f"/sow {VALID_TRANSCRIPT}"},
                "space": {"name": "spaces/AAAA"},
            },
        )

    assert res.status_code == 200
    # The immediate reply is an acknowledgement, not the finished card.
    assert "cardsV2" not in res.json()
    assert "shortly" in res.json()["text"]
    # The card is delivered out of band once generation finishes.
    assert post.called
    assert "cardsV2" in post.call_args[0][1]


def test_chat_async_failure_is_reported_into_thread(client):
    """After the webhook returns there is no HTTP response left to fail with."""
    with patch("app.api.routes_chat.GOOGLE_CHAT_ASYNC", True), patch(
        "app.api.routes_chat.GOOGLE_CHAT_SA_KEY", "/fake/key.json"
    ), patch("app.api.routes_chat.generate_sow", side_effect=RuntimeError("boom")), patch(
        "app.api.routes_chat.post_message_to_space", return_value=True
    ) as post:
        client.post(
            "/chat",
            json={
                "type": "MESSAGE",
                "message": {"argumentText": f"/sow {VALID_TRANSCRIPT}"},
                "space": {"name": "spaces/AAAA"},
            },
        )

    assert post.called
    assert "failed" in post.call_args[0][1]["text"].lower()


def test_chat_falls_back_to_sync_without_service_account(client):
    with patch("app.api.routes_chat.GOOGLE_CHAT_SA_KEY", ""), patch(
        "app.api.routes_chat.generate_sow", return_value=PIPELINE_RESULT
    ):
        res = client.post(
            "/chat",
            json={
                "type": "MESSAGE",
                "message": {"argumentText": f"/sow {VALID_TRANSCRIPT}"},
                "space": {"name": "spaces/AAAA"},
            },
        )
    assert res.status_code == 200
    assert "cardsV2" in res.json()


def test_chat_reports_pipeline_failure_as_message(client):
    """Chat must get a readable message, never an opaque non-200."""
    with patch("app.api.routes_chat.generate_sow", side_effect=RuntimeError("boom")):
        res = client.post(
            "/chat",
            json={"type": "MESSAGE", "message": {"argumentText": f"/sow {VALID_TRANSCRIPT}"}},
        )
    assert res.status_code == 200
    assert "failed" in res.json()["text"].lower()


def test_generate_sow_reports_quota_as_429(client):
    """Quota exhaustion is a rate limit, not a server fault, and the message
    must say so rather than surfacing as a generic timeout or 500."""
    from app.services.sow_service import QuotaExceededError

    with patch(
        "app.api.routes_sow.generate_sow",
        side_effect=QuotaExceededError("daily quota reached"),
    ):
        res = client.post("/api/generate-sow", json={"transcript": VALID_TRANSCRIPT})

    assert res.status_code == 429
    assert "quota" in res.json()["detail"].lower()
