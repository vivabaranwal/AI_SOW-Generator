"""Render a generated SOW as a formatted document.

The DOCX output follows Brainvire's standard Statement of Work structure: a cover
block, numbered scope sections, the standard tables (deliverables, assumptions,
dependencies, risks, team), and the fixed contractual sections from
app.core.boilerplate, ending in a signature block.

Project-specific content comes from the model; contractual language is inserted
verbatim from the boilerplate module and is never model-generated.
"""

import io
import re
from datetime import datetime

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from app.core import boilerplate as bp

BRAND_HEX = "1F4E79"
BRAND_RGB = RGBColor(31, 78, 121)


# Characters XML 1.0 forbids; python-docx raises on them.
_XML_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _clean(value):
    """Recursively strip characters that cannot be stored in a .docx file."""
    if isinstance(value, str):
        return _XML_ILLEGAL.sub("", value)
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    return value


# ── Normalisation ─────────────────────────────────────────────────────────────
# The frontend and the API may hand over either the rich nested structure or a
# flattened legacy shape, so every accessor tolerates both.

def _as_list(value) -> list:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        return [line.strip() for line in value.split("\n") if line.strip()]
    return []


def _text_of(item, *keys: str) -> str:
    """Pull the first present key from a dict, or return a plain string as-is."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        for k in keys:
            if item.get(k):
                return str(item[k])
    return ""


# ── DOCX helpers ──────────────────────────────────────────────────────────────

def _set_cell_bg(cell, hex_color: str):
    tc_pr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _header_row(table, headers: list, bg_hex: str = BRAND_HEX):
    for idx, text in enumerate(headers):
        cell = table.rows[0].cells[idx]
        cell.text = str(text)
        for run in cell.paragraphs[0].runs:
            run.font.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)
            run.font.size = Pt(10)
        _set_cell_bg(cell, bg_hex)


def _cell_lines(cell, lines: list, bullet: bool = True):
    """Write multiple lines into a table cell, first replacing its empty para."""
    lines = [str(l) for l in lines if str(l).strip()]
    if not lines:
        cell.text = "—"
        return
    cell.text = ("• " if bullet else "") + lines[0]
    for line in lines[1:]:
        p = cell.add_paragraph(("• " if bullet else "") + line)
        p.paragraph_format.space_after = Pt(2)
    for p in cell.paragraphs:
        for run in p.runs:
            run.font.size = Pt(9.5)


def _heading(doc, text: str, level: int = 1):
    h = doc.add_heading(text, level=level)
    h.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    h.paragraph_format.space_after = Pt(6)
    for run in h.runs:
        run.font.color.rgb = BRAND_RGB
    return h


def _para(doc, text: str, size: float = 10.5):
    if not text:
        return None
    p = doc.add_paragraph(str(text))
    p.paragraph_format.space_after = Pt(6)
    for run in p.runs:
        run.font.size = Pt(size)
    return p


def _bullets(doc, items: list, size: float = 10.5):
    for item in items:
        if not str(item).strip():
            continue
        p = doc.add_paragraph(str(item), style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        for run in p.runs:
            run.font.size = Pt(size)


def _separator(doc):
    sep = doc.add_paragraph()
    sep.paragraph_format.space_before = Pt(4)
    sep.paragraph_format.space_after = Pt(10)
    pPr = sep._element.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "24")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), BRAND_HEX)
    pBdr.append(bottom)
    pPr.append(pBdr)
    return sep


def _numbered_table(doc, items: list, header: str = "Description"):
    """Render a numbered '#' + text table, as used for Assumptions."""
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    _header_row(table, ["#", header])
    table.columns[0].width = Inches(0.5)
    for idx, item in enumerate(items, 1):
        row = table.add_row()
        row.cells[0].text = str(idx)
        row.cells[1].text = str(item)
        for cell in row.cells:
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9.5)
    return table


# ── Plain text rendering ──────────────────────────────────────────────────────

def generate_plaintext_sow(sow_data: dict) -> str:
    d = sow_data or {}
    client = d.get("client_name") or "CLIENT"
    out: list[str] = []

    def h(title):
        out.extend(["", "=" * 70, title.upper(), "=" * 70])

    def sub(title):
        out.extend(["", f"--- {title} ---"])

    out.append("STATEMENT OF WORK (SOW)")
    out.append(f"Project Name: {d.get('project_name', 'N/A')}")
    out.append(f"Client: {client}")
    out.append(f"Domain: {d.get('domain', 'N/A')}")
    out.append(f"Prepared: {datetime.now().strftime('%d %B %Y')}")
    out.append("Version No: 1.0")

    h("Project Objectives")
    out.append(bp.render(bp.PROJECT_OBJECTIVES, client))

    h("Scope of Work")
    sub("Project Background & Opportunity")
    out.append(d.get("project_background", ""))

    if d.get("project_approach"):
        sub("Project Approach")
        out.append(d["project_approach"])

    for stage in _as_list(d.get("delivery_stages")):
        out.append(f"\n{_text_of(stage, 'stage_name')}:")
        out.append(f"  {_text_of(stage, 'description')}")

    h("Implementation Phases")
    for i, phase in enumerate(_as_list(d.get("phases")), 1):
        name = _text_of(phase, "phase_name") or f"Phase {i}"
        out.append(f"\n{name} ({_text_of(phase, 'estimated_duration') or 'TBD'})")
        out.append(_text_of(phase, "description"))

    h("Deliverables")
    for ws in _as_list(d.get("workstream_deliverables")):
        out.append(f"\nWorkstream: {_text_of(ws, 'workstream')}")
        if isinstance(ws, dict):
            if ws.get("activities"):
                out.append("  Activities:")
                out.extend(f"    - {a}" for a in _as_list(ws["activities"]))
            if ws.get("deliverables"):
                out.append("  Deliverables:")
                out.extend(f"    - {x}" for x in _as_list(ws["deliverables"]))
    for item in _as_list(d.get("deliverables")):
        out.append(f"  - {item}")

    h("Quality Assurance")
    out.append(bp.render(bp.QA_INTRO, client))
    out.extend(f"  - {a}" for a in bp.render_all(bp.QA_ACTIVITIES, client))
    sub("Key outputs")
    out.extend(f"  - {a}" for a in bp.render_all(bp.QA_OUTPUTS, client))

    h("Project Management")
    out.extend(f"  - {a}" for a in bp.render_all(bp.PROJECT_MANAGEMENT, client))

    h("Assumptions")
    all_assumptions = _as_list(d.get("assumptions")) + bp.render_all(
        bp.STANDARD_ASSUMPTIONS, client
    ) + [bp.BROWSER_SUPPORT_ASSUMPTION, bp.BROWSER_VERSION_ASSUMPTION]
    for i, a in enumerate(all_assumptions, 1):
        out.append(f"{i:>3}. {a}")

    h("Technical Stack")
    out.extend(f"  - {t}" for t in _as_list(d.get("tech_stack")))

    h("Project Team Structure")
    for role in _as_list(d.get("team_structure")):
        if isinstance(role, dict):
            out.append(f"  {role.get('role', '')}: {role.get('responsibilities', '')}")
        else:
            out.append(f"  - {role}")
    sub("Onshore Team Involvement")
    out.extend(f"  - {x}" for x in bp.ONSHORE_TEAM_INVOLVEMENT)

    h("Project Dependencies")
    for dep in _as_list(d.get("dependencies")):
        if isinstance(dep, dict):
            out.append(f"  - {dep.get('dependency', '')}")
            out.append(f"      Responsibility: {dep.get('responsibility', 'Client')}")
            out.append(f"      Impact if delayed: {dep.get('impact_if_delayed', '')}")
        else:
            out.append(f"  - {dep}")

    h("Project Risks")
    for risk in _as_list(d.get("risks")):
        if isinstance(risk, dict):
            out.append(f"  - Risk: {risk.get('risk', '')}")
            out.append(f"      Impact: {risk.get('potential_impact', '')}")
            out.append(f"      Mitigation: {risk.get('mitigation_strategy', '')}")
            out.append(f"      Owner: {risk.get('owner', '')}")
        else:
            out.append(f"  - {risk}")

    h("Out of Scope")
    oos = _as_list(d.get("out_of_scope"))
    if oos and isinstance(oos[0], dict):
        for group in oos:
            sub(group.get("phase_name", "General"))
            out.extend(f"  - {x}" for x in _as_list(group.get("exclusions")))
    else:
        out.extend(f"  - {x}" for x in oos)

    h("Responsibilities")
    sub(f"{bp.VENDOR_SHORT_NAME}'s Responsibility")
    out.extend(f"  - {x}" for x in bp.VENDOR_RESPONSIBILITIES)
    sub("CLIENT Responsibility")
    out.extend(f"  - {x}" for x in bp.CLIENT_RESPONSIBILITIES)

    h("Professional Fees")
    out.append(bp.PROFESSIONAL_FEES)
    sub("Payment Terms")
    out.extend(f"  - {x}" for x in bp.render_all(bp.PAYMENT_TERMS, client))

    h("SOW Duration")
    out.append(bp.render(bp.SOW_DURATION, client))

    h("Warranty")
    out.append(bp.WARRANTY_MAIN)
    sub("Remedy")
    out.extend(f"  - {x}" for x in bp.WARRANTY_REMEDY)
    sub("Exclusions")
    out.append(bp.WARRANTY_EXCLUSIONS_INTRO)
    out.extend(f"  {x}" for x in bp.WARRANTY_EXCLUSIONS)
    sub("Limitation")
    out.append(bp.WARRANTY_LIMITATION)

    h("Acceptance of Deliverables")
    out.extend(f"  - {x}" for x in bp.render_all(bp.ACCEPTANCE_OF_DELIVERABLES, client))

    out.extend(["", "=" * 70, "", f"{bp.VENDOR_LEGAL_NAME}".ljust(40) + client])
    out.append("Signature: ______________________".ljust(40) + "Signature: ______________________")
    out.append(f"Print Name: {bp.VENDOR_SIGNATORY_NAME}".ljust(40) + "Print Name: ______________________")
    out.append(f"Title: {bp.VENDOR_SIGNATORY_TITLE}".ljust(40) + "Title: ______________________")
    out.append("Date: ______________".ljust(40) + "Date: ______________")

    return "\n".join(out)


# ── DOCX rendering ────────────────────────────────────────────────────────────

def generate_docx_sow(sow_data: dict) -> bytes:
    """Generate a formal Brainvire-format Statement of Work as DOCX bytes."""
    d = _clean(sow_data or {})
    client = d.get("client_name") or "CLIENT"

    doc = Document()

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(32, 32, 32)

    for section in doc.sections:
        section.top_margin = Inches(0.9)
        section.bottom_margin = Inches(0.9)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)

    # ── Cover ────────────────────────────────────────────────────────────────
    title = doc.add_paragraph()
    title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    run = title.add_run("STATEMENT OF WORK (SOW)")
    run.font.size = Pt(24)
    run.font.bold = True
    run.font.color.rgb = BRAND_RGB

    _separator(doc)

    meta = doc.add_table(rows=5, cols=2)
    meta.style = "Table Grid"
    for idx, (label, value) in enumerate([
        ("Project Name", d.get("project_name", "N/A")),
        ("Client", client),
        ("Domain", d.get("domain", "N/A")),
        ("Prepared Date", datetime.now().strftime("%d %B %Y")),
        ("Version No", "1.0"),
    ]):
        row = meta.rows[idx]
        row.cells[0].text = label
        for r in row.cells[0].paragraphs[0].runs:
            r.font.bold = True
            r.font.color.rgb = RGBColor(255, 255, 255)
        _set_cell_bg(row.cells[0], BRAND_HEX)
        row.cells[1].text = str(value)

    doc.add_paragraph()

    # ── 1. Project Objectives ────────────────────────────────────────────────
    _heading(doc, "1. Project Objectives")
    _para(doc, bp.render(bp.PROJECT_OBJECTIVES, client))

    # ── 2. Scope of Work ─────────────────────────────────────────────────────
    _heading(doc, "2. Scope of Work")
    _heading(doc, "2.1 Project Background & Opportunity", level=2)
    for para in str(d.get("project_background", "")).split("\n"):
        _para(doc, para.strip())

    if d.get("project_approach"):
        _heading(doc, "2.2 Project Approach", level=2)
        for para in str(d["project_approach"]).split("\n"):
            _para(doc, para.strip())

    stages = _as_list(d.get("delivery_stages"))
    if stages:
        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        _header_row(table, ["Phase", "Description"])
        table.columns[0].width = Inches(1.6)
        for stage in stages:
            row = table.add_row()
            row.cells[0].text = _text_of(stage, "stage_name")
            row.cells[1].text = _text_of(stage, "description")
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(9.5)
        doc.add_paragraph()

    # ── 3. Implementation Phases ─────────────────────────────────────────────
    _heading(doc, "3. Implementation Phases")
    for i, phase in enumerate(_as_list(d.get("phases")), 1):
        name = _text_of(phase, "phase_name") or f"Phase {i}"
        _heading(doc, f"3.{i} {name}", level=2)
        _para(doc, _text_of(phase, "description"))
        dur = doc.add_paragraph()
        dur.add_run("Duration: ").bold = True
        dur.add_run(_text_of(phase, "estimated_duration") or "TBD")
        for r in dur.runs:
            r.font.size = Pt(10)

        for st in _as_list(phase.get("stage_timeline") if isinstance(phase, dict) else []):
            _para(doc, f"    {_text_of(st, 'stage_name')}: {_text_of(st, 'description')}", size=9.5)

    # ── 4. Deliverables ──────────────────────────────────────────────────────
    _heading(doc, "4. Deliverables")
    workstreams = _as_list(d.get("workstream_deliverables"))
    if workstreams:
        table = doc.add_table(rows=1, cols=3)
        table.style = "Table Grid"
        _header_row(table, ["Workstream", "Activities", "Deliverables"])
        table.columns[0].width = Inches(1.5)
        for ws in workstreams:
            row = table.add_row()
            row.cells[0].text = _text_of(ws, "workstream")
            for r in row.cells[0].paragraphs[0].runs:
                r.font.bold = True
                r.font.size = Pt(9.5)
            _cell_lines(row.cells[1], _as_list(ws.get("activities") if isinstance(ws, dict) else []))
            _cell_lines(row.cells[2], _as_list(ws.get("deliverables") if isinstance(ws, dict) else []))
        doc.add_paragraph()

    legacy_deliverables = _as_list(d.get("deliverables"))
    if legacy_deliverables:
        _bullets(doc, legacy_deliverables)

    # ── 5. Quality Assurance ─────────────────────────────────────────────────
    _heading(doc, "5. Quality Assurance")
    _para(doc, bp.render(bp.QA_INTRO, client))
    _bullets(doc, bp.render_all(bp.QA_ACTIVITIES, client))
    _para(doc, "The key output of the Quality Assurance phase will be:")
    _bullets(doc, bp.render_all(bp.QA_OUTPUTS, client))

    # ── 6. Project Management ────────────────────────────────────────────────
    _heading(doc, "6. Project Management")
    _bullets(doc, bp.render_all(bp.PROJECT_MANAGEMENT, client))

    # ── 7. Assumptions ───────────────────────────────────────────────────────
    _heading(doc, "7. Assumptions")
    all_assumptions = (
        _as_list(d.get("assumptions"))
        + bp.render_all(bp.STANDARD_ASSUMPTIONS, client)
        + [bp.BROWSER_SUPPORT_ASSUMPTION, bp.BROWSER_VERSION_ASSUMPTION]
    )
    _numbered_table(doc, all_assumptions)
    doc.add_paragraph()

    # ── 8. Project Schedule ──────────────────────────────────────────────────
    _heading(doc, "8. Project Schedule")
    _para(doc, d.get("project_schedule_note") or
          "A detailed project schedule will be finalized and shared during the first "
          "week of the project.")
    sched = doc.add_table(rows=1, cols=2)
    sched.style = "Table Grid"
    _header_row(sched, ["Phase", "Duration"])
    for phase in _as_list(d.get("phases")):
        row = sched.add_row()
        row.cells[0].text = _text_of(phase, "phase_name")
        row.cells[1].text = _text_of(phase, "estimated_duration") or "TBD"
        for cell in row.cells:
            for p in cell.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9.5)
    doc.add_paragraph()
    _para(doc, bp.SCHEDULE_NOTE, size=9.5)
    _heading(doc, "Schedule Assumptions", level=2)
    _bullets(doc, bp.SCHEDULE_ASSUMPTIONS, size=9.5)

    # ── 9. Technical Stack ───────────────────────────────────────────────────
    _heading(doc, "9. Technical Stack")
    _bullets(doc, _as_list(d.get("tech_stack")))

    # ── 10. Team Structure ───────────────────────────────────────────────────
    _heading(doc, "10. Project Team Structure")
    roles = _as_list(d.get("team_structure"))
    if roles and isinstance(roles[0], dict):
        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        _header_row(table, ["Role", "Responsibilities"])
        table.columns[0].width = Inches(1.9)
        for role in roles:
            row = table.add_row()
            row.cells[0].text = role.get("role", "")
            for r in row.cells[0].paragraphs[0].runs:
                r.font.bold = True
                r.font.size = Pt(9.5)
            row.cells[1].text = role.get("responsibilities", "")
            for p in row.cells[1].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9.5)
        doc.add_paragraph()
    else:
        _bullets(doc, roles)

    _heading(doc, "Onshore Team Involvement", level=2)
    _bullets(doc, bp.ONSHORE_TEAM_INVOLVEMENT, size=9.5)

    # ── 11. Dependencies ─────────────────────────────────────────────────────
    _heading(doc, "11. Project Dependencies")
    deps = _as_list(d.get("dependencies"))
    if deps and isinstance(deps[0], dict):
        table = doc.add_table(rows=1, cols=3)
        table.style = "Table Grid"
        _header_row(table, ["Dependency", "Responsibility", "Impact if Delayed"])
        for dep in deps:
            row = table.add_row()
            row.cells[0].text = dep.get("dependency", "")
            row.cells[1].text = dep.get("responsibility", "Client")
            row.cells[2].text = dep.get("impact_if_delayed", "")
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(9.5)
        doc.add_paragraph()
    else:
        _bullets(doc, deps)

    # ── 12. Risks ────────────────────────────────────────────────────────────
    _heading(doc, "12. Project Risks")
    risks = _as_list(d.get("risks"))
    if risks and isinstance(risks[0], dict):
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        _header_row(table, ["Risk", "Potential Impact", "Mitigation Strategy", "Owner"])
        for risk in risks:
            row = table.add_row()
            row.cells[0].text = risk.get("risk", "")
            row.cells[1].text = risk.get("potential_impact", "")
            row.cells[2].text = risk.get("mitigation_strategy", "")
            row.cells[3].text = risk.get("owner", "")
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(9)
        doc.add_paragraph()
    else:
        _bullets(doc, risks)

    # ── 13. Out of Scope ─────────────────────────────────────────────────────
    _heading(doc, "13. Out of Scope")
    oos = _as_list(d.get("out_of_scope"))
    if oos and isinstance(oos[0], dict):
        for group in oos:
            _heading(doc, group.get("phase_name", "General"), level=2)
            _bullets(doc, _as_list(group.get("exclusions")), size=9.5)
    else:
        _bullets(doc, oos)

    # ── 14. Responsibilities ─────────────────────────────────────────────────
    _heading(doc, "14. Responsibilities")
    _heading(doc, f"{bp.VENDOR_SHORT_NAME}'s Responsibility", level=2)
    _bullets(doc, bp.VENDOR_RESPONSIBILITIES)
    _heading(doc, "CLIENT Responsibility", level=2)
    _bullets(doc, bp.CLIENT_RESPONSIBILITIES)

    # ── 15. Fees & payment ───────────────────────────────────────────────────
    _heading(doc, "15. Professional Fees")
    _para(doc, bp.PROFESSIONAL_FEES)
    _heading(doc, "Payment Terms", level=2)
    _bullets(doc, bp.render_all(bp.PAYMENT_TERMS, client), size=9.5)

    _heading(doc, "16. SOW Duration")
    _para(doc, bp.render(bp.SOW_DURATION, client))

    # ── 17. Warranty ─────────────────────────────────────────────────────────
    _heading(doc, "17. Warranty")
    _para(doc, bp.WARRANTY_MAIN)
    _heading(doc, "Remedy", level=2)
    _bullets(doc, bp.WARRANTY_REMEDY, size=9.5)
    _heading(doc, "Exclusions", level=2)
    _para(doc, bp.WARRANTY_EXCLUSIONS_INTRO, size=9.5)
    _bullets(doc, bp.WARRANTY_EXCLUSIONS, size=9.5)
    _heading(doc, "Limitation", level=2)
    _para(doc, bp.WARRANTY_LIMITATION, size=9.5)

    # ── 18. Acceptance ───────────────────────────────────────────────────────
    _heading(doc, "18. Acceptance of Deliverables")
    _bullets(doc, bp.render_all(bp.ACCEPTANCE_OF_DELIVERABLES, client), size=9.5)

    # ── Signatures ───────────────────────────────────────────────────────────
    doc.add_paragraph()
    _separator(doc)
    sig = doc.add_table(rows=5, cols=2)
    sig.style = "Table Grid"
    rows = [
        (bp.VENDOR_LEGAL_NAME, client),
        ("Signature: ______________________", "Signature: ______________________"),
        (f"Print Name: {bp.VENDOR_SIGNATORY_NAME}", "Print Name: ______________________"),
        (f"Title: {bp.VENDOR_SIGNATORY_TITLE}", "Title: ______________________"),
        ("Date: ______________", "Date: ______________"),
    ]
    for idx, (left, right) in enumerate(rows):
        sig.rows[idx].cells[0].text = left
        sig.rows[idx].cells[1].text = right
        if idx == 0:
            for cell in sig.rows[idx].cells:
                for r in cell.paragraphs[0].runs:
                    r.font.bold = True

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()
