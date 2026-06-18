import io
from datetime import datetime
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

def generate_plaintext_sow(sow_data):
    lines = []
    lines.append(f"PROJECT NAME: {sow_data.get('project_name', 'N/A')}")
    lines.append(f"DOMAIN: {sow_data.get('domain', 'N/A')}")
    lines.append("\n--- BACKGROUND ---")
    lines.append(sow_data.get('project_background', ''))
    
    lines.append("\n--- PHASES ---")
    for p in sow_data.get("phases", []):
        lines.append(f"{p.get('phase_name', 'Phase')} ({p.get('estimated_duration', 'TBD')}):")
        lines.append(p.get('description', ''))
        
    lines.append("\n--- DELIVERABLES ---")
    for d in sow_data.get("deliverables", []):
        lines.append(f"- {d}")
        
    lines.append("\n--- ASSUMPTIONS ---")
    for a in sow_data.get("assumptions", []):
        lines.append(f"- {a}")
        
    lines.append("\n--- TECH STACK ---")
    for t in sow_data.get("tech_stack", []):
        lines.append(f"- {t}")
        
    lines.append("\n--- TEAM STRUCTURE ---")
    for t in sow_data.get("team_structure", []):
        lines.append(f"- {t}")
        
    lines.append("\n--- DEPENDENCIES ---")
    for d in sow_data.get("dependencies", []):
        lines.append(f"- {d}")
        
    lines.append("\n--- RISKS ---")
    for r in sow_data.get("risks", []):
        lines.append(f"- {r}")
        
    lines.append("\n--- OUT OF SCOPE ---")
    for o in sow_data.get("out_of_scope", []):
        lines.append(f"- {o}")
        
    return "\n".join(lines)

# ── DOCX helper utilities ──────────────────────────────────────────────────────

def _set_cell_bg(cell, hex_color: str):
    """Apply a solid background fill to a table cell."""
    tc_pr = cell._element.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hex_color)
    tc_pr.append(shd)

def _add_header_row(table, headers: list, bg_hex: str = '1F4E79'):
    """Style a header row with white bold text on a dark background."""
    hdr_cells = table.rows[0].cells
    for idx, text in enumerate(headers):
        cell = hdr_cells[idx]
        cell.text = text
        run = cell.paragraphs[0].runs[0]
        run.font.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)
        _set_cell_bg(cell, bg_hex)

def _add_section_heading(doc, text: str, level: int = 1, space_before: int = 12):
    h = doc.add_heading(text, level=level)
    h.paragraph_format.space_before = Pt(space_before)
    h.paragraph_format.space_after = Pt(6)
    return h

def _add_separator(doc):
    """Adds a blue horizontal rule paragraph."""
    sep = doc.add_paragraph()
    sep.paragraph_format.space_before = Pt(4)
    sep.paragraph_format.space_after = Pt(10)
    pPr = sep._element.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '24')
    bottom.set(qn('w:space'), '1')
    bottom.set(qn('w:color'), '1F4E79')
    pBdr.append(bottom)
    pPr.append(pBdr)

def _add_bulleted_section(doc, title: str, items: list, number: str = ''):
    """Generic numbered-title + bulleted list section."""
    label = f"{number}. {title}" if number else title
    _add_section_heading(doc, label)
    if items:
        for item in items:
            p = doc.add_paragraph(str(item), style='List Bullet')
            p.paragraph_format.space_after = Pt(3)
    else:
        doc.add_paragraph("None specified.", style='Normal')
    doc.add_paragraph()

# ── Main enterprise DOCX generator ────────────────────────────────────────────

def generate_docx_sow(sow_data):
    """Generate a formal, enterprise-grade Statement of Work DOCX document."""

    doc = Document()

    # ── Global font defaults ──────────────────────────────────────────────────
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Arial'
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(32, 32, 32)

    # ── Margins ───────────────────────────────────────────────────────────────
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # ══════════════════════════════════════════════════════════════════════════
    # TITLE
    # ══════════════════════════════════════════════════════════════════════════
    title_para = doc.add_paragraph()
    title_para.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    title_run = title_para.add_run("STATEMENT OF WORK")
    title_run.font.size = Pt(24)
    title_run.font.bold = True
    title_run.font.color.rgb = RGBColor(31, 78, 121)

    _add_separator(doc)

    # ── Metadata table ────────────────────────────────────────────────────────
    meta_table = doc.add_table(rows=4, cols=2)
    meta_table.style = 'Light Grid Accent 1'
    meta_fields = [
        ("Project Name",  sow_data.get("project_name", "N/A")),
        ("Domain",        sow_data.get("domain", "N/A")),
        ("Prepared Date", datetime.now().strftime("%B %d, %Y")),
        ("SOW Version",   "1.0"),
    ]
    for idx, (label, value) in enumerate(meta_fields):
        row = meta_table.rows[idx]
        # Label cell
        row.cells[0].text = label
        lbl_run = row.cells[0].paragraphs[0].runs[0]
        lbl_run.font.bold = True
        lbl_run.font.color.rgb = RGBColor(255, 255, 255)
        _set_cell_bg(row.cells[0], '1F4E79')
        # Value cell
        row.cells[1].text = value

    doc.add_paragraph()  # spacing

    # ══════════════════════════════════════════════════════════════════════════
    # 1. PROJECT BACKGROUND
    # ══════════════════════════════════════════════════════════════════════════
    _add_section_heading(doc, "1. Project Background")
    doc.add_paragraph(sow_data.get("project_background", "N/A"))
    doc.add_paragraph()

    # ══════════════════════════════════════════════════════════════════════════
    # 2. SCOPE OF WORK — PHASES
    # ══════════════════════════════════════════════════════════════════════════
    _add_section_heading(doc, "2. Scope of Work")
    phases = sow_data.get("phases", [])
    if phases:
        for idx, phase in enumerate(phases, 1):
            ph = doc.add_heading(f"Phase {idx}: {phase.get('phase_name', '')}", level=2)
            ph.paragraph_format.space_before = Pt(8)
            doc.add_paragraph(phase.get("description", ""))
            dur = doc.add_paragraph()
            dur.add_run("Duration: ").bold = True
            dur.add_run(phase.get("estimated_duration", "TBD"))
            doc.add_paragraph()
    else:
        doc.add_paragraph("No phases specified.")
        doc.add_paragraph()

    # ══════════════════════════════════════════════════════════════════════════
    # 3. DELIVERABLES
    # ══════════════════════════════════════════════════════════════════════════
    _add_bulleted_section(doc, "Deliverables", sow_data.get("deliverables", []), number="3")

    # ══════════════════════════════════════════════════════════════════════════
    # 4. TECHNICAL STACK & TEAM
    # ══════════════════════════════════════════════════════════════════════════
    _add_section_heading(doc, "4. Technology Stack & Team Structure")

    tech_team_table = doc.add_table(rows=1, cols=2)
    tech_team_table.style = 'Light Grid Accent 1'
    _add_header_row(tech_team_table, ["Technology Stack", "Team Structure"])

    tech = sow_data.get("tech_stack", [])
    team = sow_data.get("team_structure", [])
    max_rows = max(len(tech), len(team), 1)
    for i in range(max_rows):
        row = tech_team_table.add_row()
        row.cells[0].text = tech[i] if i < len(tech) else ""
        row.cells[1].text = team[i] if i < len(team) else ""

    doc.add_paragraph()

    # ══════════════════════════════════════════════════════════════════════════
    # 5. ASSUMPTIONS & DEPENDENCIES
    # ══════════════════════════════════════════════════════════════════════════
    _add_bulleted_section(doc, "Assumptions", sow_data.get("assumptions", []), number="5")
    _add_bulleted_section(doc, "Dependencies", sow_data.get("dependencies", []), number="6")
    _add_bulleted_section(doc, "Out of Scope", sow_data.get("out_of_scope", []), number="7")

    # ══════════════════════════════════════════════════════════════════════════
    # 6. RISK ASSESSMENT TABLE
    # ══════════════════════════════════════════════════════════════════════════
    _add_section_heading(doc, "8. Risk Assessment")
    risk_table = doc.add_table(rows=1, cols=2)
    risk_table.style = 'Light Grid Accent 1'
    _add_header_row(risk_table, ["Risk", "Mitigation / Notes"])
    risks = sow_data.get("risks", [])
    if risks:
        for risk in risks:
            r = risk_table.add_row()
            r.cells[0].text = str(risk)
            r.cells[1].text = ""
    else:
        r = risk_table.add_row()
        r.cells[0].text = "None identified"
        r.cells[1].text = ""
    doc.add_paragraph()

    # ══════════════════════════════════════════════════════════════════════════
    # 9. APPROVAL & SIGNATURES
    # ══════════════════════════════════════════════════════════════════════════
    _add_section_heading(doc, "9. Approval & Authorization")
    sig_table = doc.add_table(rows=3, cols=2)
    sig_table.style = 'Table Grid'
    sig_rows = [
        ("Client Name & Title",        "_" * 35),
        ("Client Signature & Date",    "_" * 35),
        ("Vendor Representative",      "_" * 35),
    ]
    for idx, (label, blank) in enumerate(sig_rows):
        sig_table.rows[idx].cells[0].text = label
        sig_table.rows[idx].cells[0].paragraphs[0].runs[0].font.bold = True
        sig_table.rows[idx].cells[1].text = blank

    # ── Save to buffer ────────────────────────────────────────────────────────
    doc_io = io.BytesIO()
    doc.save(doc_io)
    doc_io.seek(0)
    return doc_io.getvalue()
