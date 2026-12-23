"""Deployment behaviour: status, model fallback, defaults and the .docx endpoint."""

import io
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.api import routes_status
from app.core import config
from app.main import app
from app.services import model_service, sow_service
from tests.test_api import VALID_TRANSCRIPT
from tests.test_document_service import RICH_SOW


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(routes_status, "_count_cache", (float("-inf"), None))
    with TestClient(app) as c:
        yield c


# ── Health and status ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("path", ["/", "/health"])
def test_health_names_missing_keys_and_stays_up(client, path):
    res = client.get(path)
    assert res.status_code == 200
    assert res.json()["configured"] is False
    assert "GEMINI_API_KEY" in res.json()["message"]


def test_status_without_keys(client):
    body = client.get("/api/status").json()
    assert body["model"] == config.GEMINI_MODEL
    assert body["keys"] == {"GEMINI_API_KEY": False, "PINECONE_API_KEY": False}
    assert body["index"] == {"name": config.PINECONE_INDEX_NAME, "vector_count": None}
    assert "state" in body["seeding"]


def test_status_reports_vector_count_but_never_key_values(client, monkeypatch):
    monkeypatch.setattr(config, "PINECONE_API_KEY", "pc-secret-value")
    index = SimpleNamespace(describe_index_stats=lambda: SimpleNamespace(total_vector_count=12))
    with patch.object(routes_status, "get_pinecone_index", return_value=index):
        res = client.get("/api/status")
    assert res.json()["index"]["vector_count"] == 12
    assert res.json()["keys"]["PINECONE_API_KEY"] is True
    assert "pc-secret-value" not in res.text


def test_missing_gemini_key_is_a_clear_503(client):
    res = client.post("/api/generate-sow", json={"transcript": VALID_TRANSCRIPT})
    assert res.status_code == 503
    assert "GEMINI_API_KEY" in res.json()["detail"]


# ── Model ─────────────────────────────────────────────────────────────────────

def test_unknown_model_warns_and_names_alternatives(monkeypatch, caplog):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "test")
    monkeypatch.setattr(model_service, "_list_models", lambda: ["gemini-x", "gemini-y"])
    monkeypatch.setattr(model_service, "_model_listed", None)
    model_service.check_model()
    assert "gemini-x, gemini-y" in caplog.text
    assert model_service.model_listed() is False


def test_retired_model_falls_back_once(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "test")
    monkeypatch.setattr(model_service, "_active_model", "gemini-old")
    used = []

    def invoke(_):
        used.append(model_service.active_model())
        if used[-1] == "gemini-old":
            raise RuntimeError("404 NOT_FOUND: model gemini-old is not found")
        return {"extracted_json": {"project_name": "P"}, "validation_passed": True}

    monkeypatch.setattr(sow_service, "sow_app", SimpleNamespace(invoke=invoke))
    assert sow_service.generate_sow(VALID_TRANSCRIPT)["validation_passed"] is True
    assert used == ["gemini-old", config.GEMINI_FALLBACK_MODEL]


# ── .docx endpoint ────────────────────────────────────────────────────────────

def test_docx_endpoint_returns_a_word_file(client):
    res = client.post("/api/sow-docx", json=RICH_SOW)
    assert res.status_code == 200
    assert res.headers["content-type"].endswith("wordprocessingml.document")
    assert "attachment" in res.headers["content-disposition"]
    doc = Document(io.BytesIO(res.content))
    cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    assert "Dealer Portal Programme" in cells


def test_docx_endpoint_survives_control_characters(client):
    res = client.post("/api/sow-docx", json={"project_name": "Bad\x00 \x0bname \ufffe"})
    assert res.status_code == 200


@pytest.mark.parametrize(
    "body", [{}, {"project_name": "x" * 501}, {"project_name": "P", "phases": "nope"}]
)
def test_docx_endpoint_rejects_bad_input(client, body):
    res = client.post("/api/sow-docx", json=body)
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], str)


# ── Defaults ──────────────────────────────────────────────────────────────────

def test_production_defaults_in_a_clean_environment():
    """ngrok, the Chat route and the API docs all stay off when nothing is set."""
    names = {
        "ENABLE_NGROK", "CHAT_BOT_ENABLED", "ENABLE_DOCS", "GEMINI_MODEL", "PORT_API",
        "GOOGLE_CHAT_VERIFY", "RENDER",
    }
    env = {k: v for k, v in os.environ.items() if k not in names}
    env["PORT"] = "10000"
    code = """
import sys, dotenv
dotenv.load_dotenv = lambda **k: False
from fastapi.testclient import TestClient
from app.core import config
from app.main import app
with TestClient(app) as c:
    assert c.get("/").status_code == 200
    assert c.post("/chat", json={"type": "MESSAGE"}).status_code == 404
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert c.get(path).status_code == 404
assert config.ENABLE_NGROK is False
assert config.PORT == 10000 and config.HOST == "0.0.0.0"
assert config.GEMINI_MODEL == "gemini-2.5-flash"
assert "pyngrok" not in sys.modules
assert "app.services.ngrok_service" not in sys.modules
"""
    done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, cwd=config.base_dir)
    assert done.returncode == 0, done.stderr
