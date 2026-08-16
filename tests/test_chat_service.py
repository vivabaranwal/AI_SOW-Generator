"""Tests for the Google Chat bot integration."""

import pytest

from app.services import chat_service
from app.services.chat_service import (
    ChatAuthError,
    build_sow_card,
    parse_command,
    verify_chat_request,
)

SOW = {
    "project_name": "Dealer Portal",
    "domain": "eCommerce",
    "project_background": "Client needs a B2B portal.",
    "phases": [{"phase_name": "Phase 1", "description": "Build portal", "estimated_duration": "6 weeks"}],
    "deliverables": ["Portal", "Docs"],
    "tech_stack": ["Shopify Plus"],
    "team_structure": ["PM"],
    "assumptions": ["Client provides API keys"],
    "dependencies": ["NetSuite sandbox"],
    "risks": ["Scope creep"],
    "out_of_scope": ["Mobile app"],
}


# ── Command parsing ───────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("/sow Build me a store", "Build me a store"),
        ("  /sow   Build me a store  ", "Build me a store"),
        ("Build me a store", "Build me a store"),
        ("/sow", ""),
        ("", ""),
    ],
)
def test_parse_command(raw, expected):
    assert parse_command(raw) == expected


def test_parse_command_strips_bot_mention():
    assert parse_command("@SOW Bot /sow Build a store", bot_name="@SOW Bot") == "Build a store"


# ── Card rendering ────────────────────────────────────────────────────────────

def test_card_shows_pass_banner():
    card = build_sow_card(SOW, True, "All good.", [], False)
    banner = card["cardsV2"][0]["card"]["sections"][0]["widgets"][0]["decoratedText"]["text"]
    assert "Validated" in banner


def test_card_shows_failure_banner():
    card = build_sow_card(SOW, False, "Hallucinated.", [{"severity": "CRITICAL"}], False)
    banner = card["cardsV2"][0]["card"]["sections"][0]["widgets"][0]["decoratedText"]["text"]
    assert "VALIDATION FAILED" in banner
    assert "Do not send" in banner


def test_card_flags_skipped_validation_distinctly():
    """A validator that never ran must not look like one that passed."""
    card = build_sow_card(SOW, True, "Could not run.", [], True)
    banner = card["cardsV2"][0]["card"]["sections"][0]["widgets"][0]["decoratedText"]["text"]
    assert "NOT FACT-CHECKED" in banner


def test_card_handles_empty_sow():
    card = build_sow_card({}, None, None, [], False)
    assert card["cardsV2"][0]["card"]["header"]["title"] == "Statement of Work"


def test_card_truncates_long_lists():
    big = dict(SOW, deliverables=[f"Item {i}" for i in range(40)])
    card = build_sow_card(big, True, "ok", [], False)
    text = str(card)
    assert "and 32 more" in text


# ── Auth ──────────────────────────────────────────────────────────────────────

def test_verify_rejects_missing_token(monkeypatch):
    monkeypatch.setattr(chat_service, "GOOGLE_CHAT_VERIFY", True)
    with pytest.raises(ChatAuthError):
        verify_chat_request(None)


def test_verify_rejects_non_bearer(monkeypatch):
    monkeypatch.setattr(chat_service, "GOOGLE_CHAT_VERIFY", True)
    with pytest.raises(ChatAuthError):
        verify_chat_request("Basic abc123")


def test_verify_requires_audience_configured(monkeypatch):
    monkeypatch.setattr(chat_service, "GOOGLE_CHAT_VERIFY", True)
    monkeypatch.setattr(chat_service, "GOOGLE_CHAT_AUDIENCE", "")
    with pytest.raises(ChatAuthError, match="GOOGLE_CHAT_AUDIENCE"):
        verify_chat_request("Bearer sometoken")


def test_verify_can_be_disabled_for_local_testing(monkeypatch):
    monkeypatch.setattr(chat_service, "GOOGLE_CHAT_VERIFY", False)
    verify_chat_request(None)  # must not raise
