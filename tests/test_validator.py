"""Tests for the validator agent (Node 3).

The validator is the safety mechanism that stops hallucinated SOWs from reaching
a client, so these tests focus on the failure modes that would silently disable
it: an unparseable model response, or a verdict that always says "passed".
"""

from unittest.mock import patch

from app.core.schema import ValidationIssue, ValidationReport
from app.graph.nodes import validate_sow

TRANSCRIPT = "Client needs a Shopify Plus store with a B2B dealer portal and NetSuite ERP sync."
CONTEXT = "Project: Wet Sounds B2C/B2B Platform. Tech Stack: Shopify Plus, NetSuite."
SOW = {"project_name": "Dealer Portal", "tech_stack": ["Shopify Plus"]}


def _state():
    return {
        "raw_transcript": TRANSCRIPT,
        "retrieved_context": CONTEXT,
        "extracted_json": SOW,
    }


def test_clean_sow_passes():
    report = ValidationReport(issues=[], summary="Fully grounded.")
    with patch("app.graph.nodes._build_llm") as build:
        build.return_value.with_structured_output.return_value.invoke.return_value = report
        result = validate_sow(_state())

    assert result["validation_passed"] is True
    assert result["validation_skipped"] is False
    assert result["validation_issues"] == []


def test_critical_issue_fails_validation():
    report = ValidationReport(
        issues=[
            ValidationIssue(
                criterion="HALLUCINATION",
                severity="CRITICAL",
                field="tech_stack",
                detail="Solana is mentioned nowhere in the transcript.",
            )
        ],
        summary="Contains a hallucinated technology.",
    )
    with patch("app.graph.nodes._build_llm") as build:
        build.return_value.with_structured_output.return_value.invoke.return_value = report
        result = validate_sow(_state())

    assert result["validation_passed"] is False
    assert len(result["validation_issues"]) == 1
    assert "CRITICAL" in result["validation_notes"]


def test_minor_issues_alone_still_pass():
    """Boilerplate warnings should not block an otherwise grounded SOW."""
    report = ValidationReport(
        issues=[
            ValidationIssue(
                criterion="ASSUMPTIONS",
                severity="MINOR",
                field="assumptions",
                detail="Assumptions read as generic boilerplate.",
            )
        ],
        summary="Grounded, with generic assumptions.",
    )
    with patch("app.graph.nodes._build_llm") as build:
        build.return_value.with_structured_output.return_value.invoke.return_value = report
        result = validate_sow(_state())

    assert result["validation_passed"] is True
    assert len(result["validation_issues"]) == 1


def test_validator_error_is_reported_not_swallowed():
    """A crashing validator must not silently report success.

    This is a regression test: the original implementation caught every
    exception and defaulted validation_passed to True, so a broken validator
    looked identical to a clean SOW on every run.
    """
    with patch("app.graph.nodes._build_llm") as build:
        build.return_value.with_structured_output.return_value.invoke.side_effect = RuntimeError(
            "model unavailable"
        )
        result = validate_sow(_state())

    assert result["validation_passed"] is False
    assert result["validation_skipped"] is True
    assert "NOT been fact-checked" in result["validation_notes"]


def test_missing_sow_fails_closed():
    result = validate_sow(
        {"raw_transcript": TRANSCRIPT, "retrieved_context": CONTEXT, "extracted_json": {}}
    )
    assert result["validation_passed"] is False
