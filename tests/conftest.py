"""Shared test setup: no real keys, no network, fresh rate limits."""

import os
import socket

import pytest

# Set before app.core.config is imported, so a developer's .env cannot leak in.
os.environ.update(
    {
        "GEMINI_API_KEY": "",
        "PINECONE_API_KEY": "",
        "ENABLE_NGROK": "false",
        "ENABLE_DOCS": "false",
        "CHAT_BOT_ENABLED": "true",  # the /chat tests need the route on
        "GOOGLE_CHAT_VERIFY": "false",
        "ALLOWED_ORIGINS": "https://my-sow.streamlit.app",
    }
)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(self, address):
        raise AssertionError(f"test tried to open a connection to {address}")

    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    from app.core.security import limiter

    limiter.reset()
