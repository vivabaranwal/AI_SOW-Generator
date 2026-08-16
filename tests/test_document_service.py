"""Tests for SOW document rendering.

The exporters must handle both the rich nested schema and older flat data, and
must always emit the fixed contractual sections regardless of what the model
returned.
"""

import io

from docx import Document

from app.core import boilerplate as bp
from app.services.document_service import generate_docx_sow, generate_plaintext_sow

RICH_SOW = {
    "project_name": "Dealer Portal Programme",
    "client_name": "Wet Sounds",
    "domain": "eCommerce",
    "project_background": "Para one.\nPara two.\nPara three.",
    "project_approach": "Agile delivery approach.",
    "delivery_stages": [
        {"stage_name": "UX / UI Design", "description": "Design work."},
        {"stage_name": "Build & Integration", "description": "Build work."},
    ],
    "phases": [
        {
            "phase_name": "Phase 1 - B2C",
            "description": "A full paragraph about phase one.",
            "estimated_duration": "10 Weeks",
            "stage_timeline": [],
        }
    ],
    "workstream_deliverables": [
        {
            "workstream": "Integration Specification",
            "activities": ["Map fields", "Document flows"],
            "deliverables": ["Mapping PDF", "Spec PDF"],
        }
    ],
    "assumptions": ["It is assumed that the Client holds a Shopify Plus plan."],
    "tech_stack": ["Shopify Plus", "NetSuite"],
    "team_structure": [
        {"role": "Technical Lead", "responsibilities": "Leads development execution."}
    ],
    "dependencies": [
        {
            "dependency": "NetSuite sandbox access",
            "responsibility": "Client",
            "impact_if_delayed": "Integration testing blocked.",
        }
    ],
    "risks": [
        {
            "risk": "Legacy API instability",
            "potential_impact": "Integration delays",
            "mitigation_strategy": "Early technical spike",
            "owner": "Development Team",
        }
    ],
    "out_of_scope": [
        {"phase_name": "Phase 1 - B2C", "exclusions": ["Headless commerce", "SEO strategy"]}
    ],
}

# Older flat shape, as produced before the structured-table schema.
LEGACY_SOW = {
    "project_name": "Legacy Project",
    "domain": "eCommerce",
    "project_background": "Some background.",
    "phases": [{"phase_name": "Phase 1", "description": "Work", "estimated_duration": "4 weeks"}],
    "deliverables": ["A deliverable"],
    "assumptions": ["An assumption"],
    "tech_stack": ["Shopify"],
    "team_structure": ["Project Manager"],
    "dependencies": ["API keys"],
    "risks": ["Some risk"],
    "out_of_scope": ["Something excluded"],
}


def _docx_text(data: dict) -> str:
    doc = Document(io.BytesIO(generate_docx_sow(data)))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.extend(c.text for c in row.cells)
    return "\n".join(parts)


# ── Structure ─────────────────────────────────────────────────────────────────

def test_docx_contains_all_standard_sections():
    text = _docx_text(RICH_SOW)
    for heading in [
        "Project Objectives",
        "Scope of Work",
        "Implementation Phases",
        "Deliverables",
        "Quality Assurance",
        "Project Management",
        "Assumptions",
        "Project Schedule",
        "Technical Stack",
        "Project Team Structure",
        "Project Dependencies",
        "Project Risks",
        "Out of Scope",
        "Responsibilities",
        "Professional Fees",
        "SOW Duration",
        "Warranty",
        "Acceptance of Deliverables",
    ]:
        assert heading in text, f"missing section: {heading}"


def test_docx_renders_structured_tables():
    doc = Document(io.BytesIO(generate_docx_sow(RICH_SOW)))
    # Cover, delivery stages, workstreams, assumptions, schedule, team,
    # dependencies, risks, signatures.
    assert len(doc.tables) >= 8


def test_docx_includes_contractual_boilerplate():
    """Payment, warranty and acceptance language must always be present, since
    it is inserted from the template rather than generated."""
    text = _docx_text(RICH_SOW)
    assert "NET 30" in text
    assert "warrants" in text.lower()
    assert bp.VENDOR_SIGNATORY_NAME in text


def test_docx_appends_standard_assumptions_to_generated_ones():
    text = _docx_text(RICH_SOW)
    assert "Shopify Plus plan" in text          # model-generated
    assert "Change Request" in text             # boilerplate
    assert "Google Chrome" in text              # browser matrix


def test_client_name_is_substituted_into_boilerplate():
    text = _docx_text(RICH_SOW)
    assert "Wet Sounds" in text


def test_structured_rows_are_rendered():
    text = _docx_text(RICH_SOW)
    assert "NetSuite sandbox access" in text
    assert "Integration testing blocked." in text
    assert "Early technical spike" in text
    assert "Leads development execution." in text


# ── Robustness ────────────────────────────────────────────────────────────────

def test_legacy_flat_shape_still_renders():
    """Older flat data must not crash the exporter."""
    text = _docx_text(LEGACY_SOW)
    assert "Legacy Project" in text
    assert "Warranty" in text


def test_empty_sow_still_produces_a_document():
    data = generate_docx_sow({})
    assert len(data) > 5000
    assert "Warranty" in _docx_text({})


def test_plaintext_includes_sections_and_boilerplate():
    text = generate_plaintext_sow(RICH_SOW)
    assert "STATEMENT OF WORK" in text
    assert "NET 30" in text
    assert "NetSuite sandbox access" in text
    assert len(text) > 15_000


def test_plaintext_handles_legacy_shape():
    text = generate_plaintext_sow(LEGACY_SOW)
    assert "Legacy Project" in text
