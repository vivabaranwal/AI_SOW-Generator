"""The Streamlit page, run headless with the API mocked."""

import json
import os
from unittest.mock import patch

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from tests.test_document_service import RICH_SOW  # noqa: E402

PAGE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "frontend.py")
STATUS = {
    "keys": {"GEMINI_API_KEY": True, "PINECONE_API_KEY": True},
    "seeding": {"state": "done"},
}
ISSUE = {
    "criterion": "HALLUCINATION", "severity": "CRITICAL",
    "field": "tech_stack", "detail": "Solana <img src=x onerror=alert(1)>",
}


class Reply:
    def __init__(self, body, status=200):
        self.status_code, self._body, self.text = status, body, json.dumps(body)

    def json(self):
        return self._body


def _get(url, **_):
    return Reply(STATUS if url.endswith("/api/status") else {"status": "healthy"})


def _run_sample(reply):
    with patch("requests.get", side_effect=_get), patch("requests.post", return_value=reply) as post:
        at = AppTest.from_file(PAGE, default_timeout=30).run()
        assert not at.exception
        next(b for b in at.button if "HR portal" in b.label).click().run()
        assert "HR portal" in at.text_area[0].value
        next(b for b in at.button if b.label == "Generate SOW").click().run()
        assert post.call_args.kwargs["json"]["transcript"] == at.text_area[0].value
    assert not at.exception
    return at


def _sow(**verdict):
    base = {"validation_passed": True, "validation_notes": "Grounded.",
            "validation_issues": [], "validation_skipped": False}
    return Reply({"status": "success", "data": RICH_SOW, **base, **verdict})


def test_sample_to_validated_sow_with_docx_download():
    at = _run_sample(_sow())
    assert "Passed fact-check" in at.success[0].value
    labels = [b.proto.label for b in at.get("download_button")]
    assert "Download as DOCX" in labels


def test_flagged_sow_lists_each_issue_escaped():
    at = _run_sample(_sow(validation_passed=False, validation_issues=[ISSUE]))
    assert "Flagged" in at.error[0].value
    page = "".join(h.proto.body for h in at.get("html"))
    assert "HALLUCINATION" in page and "Solana" in page
    assert "<img src=x" not in page


def test_unchecked_sow_is_not_shown_as_passed():
    at = _run_sample(_sow(validation_passed=False, validation_skipped=True))
    assert "Not fact-checked" in at.warning[0].value
    assert not at.success


@pytest.mark.parametrize(
    "code,title", [("quota_exceeded", "Gemini API quota reached"), ("rate_limited", "Slow down")]
)
def test_429_messages_reach_the_page(code, title):
    at = _run_sample(Reply({"detail": "Come back in a minute.", "code": code}, 429))
    assert title in at.error[0].value
    assert "Come back in a minute." in at.error[0].value


def test_configured_backend_url_is_pinned_and_https(monkeypatch):
    monkeypatch.setenv("BACKEND_API_URL", "http://my-api.onrender.com/")
    with patch("requests.get", side_effect=_get) as get:
        at = AppTest.from_file(PAGE, default_timeout=30).run()
    assert at.text_input[0].disabled
    assert get.call_args_list[0].args[0] == "https://my-api.onrender.com/health"
