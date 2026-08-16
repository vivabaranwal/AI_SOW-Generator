import sys
import os

# Resolve paths relative to this file
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import streamlit as st
import requests
import json
import time
from datetime import datetime
from typing import Dict, Any
from app.services.document_service import generate_docx_sow, generate_plaintext_sow

LOGO_PATH = os.path.join(SCRIPT_DIR, "../assets/brainvire_logo.png")
ICON_PATH = os.path.join(SCRIPT_DIR, "../assets/brainvire_icon.png")

st.set_page_config(
    page_title="AI SOW Generator | Brainvire",
    page_icon=ICON_PATH,
    layout="wide",
    initial_sidebar_state="expanded"
)

if "theme" not in st.session_state:
    st.session_state.theme = "light"
if "api_url" not in st.session_state:
    st.session_state.api_url = "http://127.0.0.1:8000"
if "generated_sow" not in st.session_state:
    st.session_state.generated_sow = None
if "sow_counter" not in st.session_state:
    st.session_state.sow_counter = 0
if "last_sow_time" not in st.session_state:
    st.session_state.last_sow_time = ""
if "validation_error" not in st.session_state:
    st.session_state.validation_error = None
if "last_error" not in st.session_state:
    st.session_state.last_error = None

# ── Design system CSS ──────────────────────────────────────────────────────────
def inject_css():
    is_dark = st.session_state.theme == "dark"

    if is_dark:
        bg           = "#0e0e10"
        surface      = "#18181b"
        surface2     = "#27272a"
        border       = "#3f3f46"
        text         = "#fafafa"
        text_sub     = "#a1a1aa"
        text_muted   = "#71717a"
        accent       = "#3b82f6"   # light blue
        accent_hover = "#2563eb"
        accent_dim   = "rgba(59,130,246,0.15)"
    else:
        bg           = "#fafafa"
        surface      = "#ffffff"
        surface2     = "#f4f4f5"
        border       = "#e4e4e7"
        text         = "#09090b"
        text_sub     = "#52525b"
        text_muted   = "#a1a1aa"
        accent       = "#2563eb"   # light blue
        accent_hover = "#1d4ed8"
        accent_dim   = "rgba(37,99,235,0.08)"

    css = f"""
    <style>
    /* ── Google Font ── */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    /* ── Token layer ── */
    :root {{
        /* keep original tokens so existing cards continue to work */
        --primary-blue:    #2563eb;
        --light-blue:      {accent_dim};
        --secondary-blue:  #1d4ed8;
        --accent-blue:     #60a5fa;
        --dark-grey:       #09090b;
        --medium-grey:     #71717a;
        --light-grey:      #e4e4e7;
        --pale-grey:       #f4f4f5;
        --white:           #ffffff;
        --success:         #10b981;
        --warning:         #f59e0b;
        --error:           #ef4444;

        /* new semantic tokens */
        --bg:              {bg};
        --surface:         {surface};
        --surface-2:       {surface2};
        --border:          {border};
        --text:            {text};
        --text-sub:        {text_sub};
        --text-muted:      {text_muted};
        --accent:          {accent};
        --accent-hover:    {accent_hover};
        --accent-dim:      {accent_dim};
        --radius-sm:       6px;
        --radius-md:       10px;
        --radius-lg:       14px;
        --shadow-xs:       0 1px 3px rgba(0,0,0,.06), 0 1px 2px rgba(0,0,0,.04);
        --shadow-sm:       0 2px 8px rgba(0,0,0,.07);
        --transition:      0.18s ease;

        /* legacy aliases */
        --text-primary:    {text};
        --bg-primary:      {bg};
        --bg-card:         {surface};
        --border-color:    {border};
    }}

    /* ── Global reset ── */
    html, body, .stApp, [data-testid="stAppViewContainer"] {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
        background-color: var(--bg) !important;
        color: var(--text) !important;
        -webkit-font-smoothing: antialiased;
    }}

    /* ── Sidebar ── */
    [data-testid="stSidebar"] {{
        background-color: var(--surface) !important;
        border-right: 1px solid var(--border) !important;
    }}
    [data-testid="stSidebar"] * {{
        color: var(--text) !important;
    }}

    /* ── Sidebar custom components ── */
    .sb-brand {{
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 4px 0 20px;
        border-bottom: 1px solid var(--border);
        margin-bottom: 20px;
    }}
    .sb-logo {{
        width: 28px; height: 28px;
        background: var(--accent);
        border-radius: 7px;
        display: flex; align-items: center; justify-content: center;
        font-size: 14px; font-weight: 700;
        color: #fff; letter-spacing: -0.5px;
        flex-shrink: 0;
    }}
    .sb-brand-text {{
        font-size: 13.5px;
        font-weight: 600;
        color: var(--text) !important;
        letter-spacing: -0.2px;
    }}
    .sb-brand-sub {{
        font-size: 11px;
        color: var(--text-muted) !important;
        font-weight: 400;
        margin-top: 1px;
    }}

    .sb-section-label {{
        font-size: 10.5px;
        font-weight: 600;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: var(--text-muted) !important;
        margin: 18px 0 8px;
    }}

    .theme-toggle-wrap {{
        display: flex;
        gap: 6px;
        margin-bottom: 4px;
    }}
    .theme-btn {{
        flex: 1;
        padding: 7px 0;
        font-size: 12.5px;
        font-weight: 500;
        text-align: center;
        border-radius: var(--radius-sm);
        border: 1px solid var(--border);
        background: var(--surface-2);
        color: var(--text-sub) !important;
        cursor: pointer;
        transition: all var(--transition);
    }}
    .theme-btn.active {{
        background: var(--accent-dim);
        border-color: var(--accent);
        color: var(--accent) !important;
        font-weight: 600;
    }}

    .status-row {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 8px 10px;
        border-radius: var(--radius-sm);
        background: var(--surface-2);
        border: 1px solid var(--border);
        margin-top: 4px;
    }}
    .status-label {{
        font-size: 12px;
        color: var(--text-muted) !important;
        font-weight: 400;
    }}
    .status-value {{
        font-size: 12px;
        font-weight: 600;
        color: var(--text) !important;
    }}
    .status-dot {{
        width: 7px; height: 7px;
        border-radius: 50%;
        display: inline-block;
        margin-right: 6px;
        background: #10b981;
    }}
    .status-dot.offline {{
        background: #f43f5e;
    }}

    /* ── Header ── */
    .page-header {{
        padding: 10px 0 28px;
        border-bottom: 1px solid var(--border);
        margin-bottom: 28px;
    }}
    .page-header-eyebrow {{
        font-size: 11.5px;
        font-weight: 500;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: var(--accent);
        margin-bottom: 8px;
    }}
    .page-header-title {{
        font-size: 26px;
        font-weight: 700;
        letter-spacing: -0.6px;
        color: var(--text);
        margin: 0;
        line-height: 1.2;
    }}
    .page-header-sub {{
        font-size: 14px;
        color: var(--text-sub);
        margin-top: 6px;
        font-weight: 400;
        line-height: 1.5;
    }}

    /* ── Transcript section ── */
    .transcript-section {{
        margin-bottom: 20px;
    }}
    .transcript-label {{
        font-size: 13px;
        font-weight: 600;
        color: var(--text) !important;
        margin-bottom: 6px;
        display: block;
    }}
    .transcript-hint {{
        font-size: 12px;
        color: var(--text-muted);
        margin-bottom: 10px;
        font-weight: 400;
    }}
    /* style Streamlit's native textarea */
    [data-testid="stTextArea"] textarea {{
        font-family: 'Inter', sans-serif !important;
        font-size: 13.5px !important;
        line-height: 1.65 !important;
        color: var(--text) !important;
        background-color: var(--surface) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-md) !important;
        box-shadow: var(--shadow-xs) !important;
        padding: 14px 16px !important;
        transition: border-color var(--transition), box-shadow var(--transition) !important;
        resize: vertical !important;
    }}
    [data-testid="stTextArea"] textarea:focus {{
        border-color: var(--accent) !important;
        box-shadow: 0 0 0 3px var(--accent-dim) !important;
        outline: none !important;
    }}
    [data-testid="stTextArea"] textarea::placeholder {{
        color: var(--text-muted) !important;
        font-size: 13px !important;
    }}
    [data-testid="stTextArea"] label {{
        display: none !important;
    }}

    /* ── Buttons ── */
    /* Primary — Generate */
    [data-testid="stButton"] button[kind="primary"] {{
        font-family: 'Inter', sans-serif !important;
        font-size: 13.5px !important;
        font-weight: 600 !important;
        letter-spacing: -0.1px !important;
        background: var(--accent) !important;
        color: #fff !important;
        border: none !important;
        border-radius: var(--radius-md) !important;
        padding: 0 24px !important;
        height: 42px !important;
        box-shadow: 0 1px 3px rgba(99,102,241,.25) !important;
        transition: background var(--transition), box-shadow var(--transition), transform var(--transition) !important;
    }}
    [data-testid="stButton"] button[kind="primary"]:hover {{
        background: var(--accent-hover) !important;
        box-shadow: 0 4px 14px rgba(99,102,241,.35) !important;
        transform: translateY(-1px) !important;
    }}
    [data-testid="stButton"] button[kind="primary"]:active {{
        transform: translateY(0) !important;
    }}

    /* Secondary — Reset */
    [data-testid="stButton"] button[kind="secondary"] {{
        font-family: 'Inter', sans-serif !important;
        font-size: 13.5px !important;
        font-weight: 500 !important;
        background: transparent !important;
        color: var(--text-sub) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-md) !important;
        padding: 0 20px !important;
        height: 42px !important;
        transition: all var(--transition) !important;
    }}
    [data-testid="stButton"] button[kind="secondary"]:hover {{
        background: var(--surface-2) !important;
        border-color: var(--text-muted) !important;
        color: var(--text) !important;
    }}

    /* Sidebar-specific buttons (theme toggle, health check) */
    [data-testid="stSidebar"] [data-testid="stButton"] button {{
        font-family: 'Inter', sans-serif !important;
        font-size: 12.5px !important;
        font-weight: 500 !important;
        background: var(--surface-2) !important;
        color: var(--text-sub) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-sm) !important;
        height: 36px !important;
        transition: all var(--transition) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover {{
        background: var(--accent-dim) !important;
        border-color: var(--accent) !important;
        color: var(--accent) !important;
    }}

    /* Sidebar text input */
    [data-testid="stSidebar"] [data-testid="stTextInput"] input {{
        font-family: 'Inter', sans-serif !important;
        font-size: 12.5px !important;
        background: var(--surface-2) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-sm) !important;
        color: var(--text) !important;
        height: 36px !important;
        transition: border-color var(--transition) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stTextInput"] input:focus {{
        border-color: var(--accent) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stTextInput"] label {{
        font-size: 11.5px !important;
        font-weight: 500 !important;
        color: var(--text-muted) !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }}

    /* Existing result cards — keep untouched, just ensure font consistency */
    .sow-card {{
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-left: 3px solid var(--accent);
        border-radius: var(--radius-lg);
        padding: 1.25rem 1.5rem;
        margin-bottom: 1rem;
        box-shadow: var(--shadow-xs);
        transition: box-shadow var(--transition);
    }}
    .sow-card:hover {{
        box-shadow: var(--shadow-sm);
    }}
    .sow-card-title {{
        color: var(--accent);
        font-size: 10.5px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.09em;
        margin-bottom: 0.5rem;
    }}
    .sow-card-content {{
        color: var(--text);
        font-size: 14px;
        line-height: 1.65;
    }}
    .sow-list-item {{
        margin-bottom: 0.4rem;
    }}

    /* JSON copy button */
    .custom-copy-btn {{
        font-family: 'Inter', sans-serif;
        font-size: 12.5px;
        font-weight: 500;
        background: var(--surface-2);
        color: var(--text-sub);
        border: 1px solid var(--border);
        padding: 7px 14px;
        border-radius: var(--radius-sm);
        cursor: pointer;
        margin-top: 10px;
        transition: all var(--transition);
    }}
    .custom-copy-btn:hover {{
        background: var(--accent-dim);
        border-color: var(--accent);
        color: var(--accent);
    }}

    /* Download buttons — ensure text is always readable */
    [data-testid="stDownloadButton"] button {{
        font-family: 'Inter', sans-serif !important;
        font-size: 13px !important;
        font-weight: 500 !important;
        background: var(--surface-2) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-md) !important;
        height: 40px !important;
        transition: all var(--transition) !important;
    }}
    [data-testid="stDownloadButton"] button:hover {{
        background: var(--accent-dim) !important;
        border-color: var(--accent) !important;
        color: var(--accent) !important;
    }}

    /* Dividers and misc */
    hr {{
        border: none;
        border-top: 1px solid var(--border) !important;
        margin: 1.5rem 0 !important;
    }}

    #MainMenu {{visibility: hidden;}}
    footer   {{visibility: hidden;}}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)

def render_header():
    st.markdown(
        """
        <div class="page-header">
            <h1 class="page-header-title">Statement of Work Generator</h1>
            <p class="page-header-sub">
                Paste a client meeting transcript and generate a structured,
                enterprise-ready SOW in seconds.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

def check_health(url):
    try:
        res = requests.get(url, timeout=5.0)
        return res.status_code == 200
    except:
        return False

def render_sidebar():
    with st.sidebar:
        # Brand block — logo image from assets path
        if os.path.exists(LOGO_PATH):
            st.image(LOGO_PATH, use_container_width=True)
        else:
            st.markdown("<div class='sb-brand-text'>Brainvire</div>", unsafe_allow_html=True)
            
        st.markdown(
            "<div style='border-bottom: 1px solid var(--border); margin: 10px 0 20px;'></div>",
            unsafe_allow_html=True
        )

        # Theme
        st.markdown('<div class="sb-section-label">Appearance</div>', unsafe_allow_html=True)
        theme_col1, theme_col2 = st.columns(2)
        with theme_col1:
            if st.button("Light", use_container_width=True):
                st.session_state.theme = "light"
                st.rerun()
        with theme_col2:
            if st.button("Dark", use_container_width=True):
                st.session_state.theme = "dark"
                st.rerun()

        # API config
        st.markdown('<div class="sb-section-label">Backend</div>', unsafe_allow_html=True)
        st.session_state.api_url = st.text_input(
            "Endpoint URL",
            value=st.session_state.api_url,
            label_visibility="visible"
        )

        if st.button("Check Health", use_container_width=True):
            if check_health(st.session_state.api_url):
                st.success("API is reachable")
            else:
                st.error("Cannot reach API")

        # Status
        st.markdown('<div class="sb-section-label">Session</div>', unsafe_allow_html=True)
        last_time = st.session_state.last_sow_time if st.session_state.last_sow_time else "—"
        st.markdown(
            f"""
            <div class="status-row">
                <span class="status-label">Documents generated</span>
                <span class="status-value">{st.session_state.sow_counter}</span>
            </div>
            <div class="status-row" style="margin-top:6px;">
                <span class="status-label">Last run</span>
                <span class="status-value">{last_time}</span>
            </div>
            """,
            unsafe_allow_html=True
        )

def extract_sow_details(response_json: Dict[str, Any]) -> Dict[str, Any]:
    data = response_json.get("data", response_json)
    if isinstance(data, dict) and "sow" in data:
        sow_data = data["sow"]
    else:
        sow_data = data
        
    if not isinstance(sow_data, dict):
        sow_data = {}

    def _safe_list(key: str) -> list:
        val = sow_data.get(key, [])
        if isinstance(val, str):
            return [line.strip() for line in val.split("\n") if line.strip()]
        return val if isinstance(val, list) else []

    phases_raw = sow_data.get("phases", [])
    phases = []
    if isinstance(phases_raw, list):
        for p in phases_raw:
            if isinstance(p, dict):
                phases.append({
                    "phase_name": p.get("phase_name", ""),
                    "description": p.get("description", ""),
                    "estimated_duration": p.get("estimated_duration", ""),
                })

    tech_stack = sow_data.get("recommended_tech_stack", sow_data.get("tech_stack", []))
    if isinstance(tech_stack, str):
        tech_stack = [item.strip() for item in tech_stack.split("\n") if item.strip()]
    elif not isinstance(tech_stack, list):
        tech_stack = []

    # Start from the raw SOW so the richer nested sections (workstreams,
    # delivery stages, structured dependency/risk tables) survive into the
    # document exporters, then normalise the fields the UI renders directly.
    result = dict(sow_data)
    result.update({
        "project_name": sow_data.get("project_name", "N/A"),
        "client_name": sow_data.get("client_name", "CLIENT"),
        "domain": sow_data.get("domain", "N/A"),
        "project_background": sow_data.get("project_background", ""),
        "phases": phases,
        "deliverables": _safe_list("deliverables"),
        "assumptions": _safe_list("assumptions"),
        "tech_stack": tech_stack,
        "team_structure": sow_data.get("team_structure") or [],
        "dependencies": sow_data.get("dependencies") or [],
        "risks": sow_data.get("risks") or [],
        "out_of_scope": sow_data.get("out_of_scope") or [],
    })
    return result

def call_generate_sow_api(transcript, api_url):
    url = f"{api_url.rstrip('/')}/api/generate-sow"
    try:
        # Generation runs two LLM calls and regularly exceeds 60s on long
        # transcripts, so the client must wait longer than the pipeline takes.
        res = requests.post(url, json={"transcript": transcript}, timeout=180.0)
        if res.status_code == 200:
            return res.json()

        try:
            err = res.json().get("detail", "Backend error")
        except Exception:
            err = res.text

        if res.status_code == 429:
            # Quota exhaustion is not a bug — say so plainly.
            st.session_state.last_error = f"🚦 Gemini API quota reached\n\n{err}"
        else:
            st.session_state.last_error = f"❌ Backend Error (HTTP {res.status_code}): {err}"
    except requests.exceptions.Timeout:
        st.session_state.last_error = (
            "⏱️ Request timed out after 3 minutes. The backend is still running — "
            "check the server log to see whether generation completed."
        )
    except requests.exceptions.ConnectionError:
        st.session_state.last_error = f"🔌 Connection Error: Cannot reach the backend at {api_url}. Please check if it's running."
    except Exception as e:
        st.session_state.last_error = f"❌ Unexpected Error: {str(e)}"
    return None

def make_detail_card(title, content):
    return f"""
    <div class="sow-card">
        <div class="sow-card-title">{title}</div>
        <div class="sow-card-content">{content}</div>
    </div>
    """

def _item_to_html(x):
    """Render a list entry that may be a plain string or a structured row."""
    if not isinstance(x, dict):
        return str(x)

    # Team role
    if "role" in x:
        return f"<strong>{x.get('role','')}</strong> — {x.get('responsibilities','')}"
    # Dependency
    if "dependency" in x:
        return (
            f"<strong>{x.get('dependency','')}</strong><br/>"
            f"<em>{x.get('responsibility','Client')}</em> · "
            f"{x.get('impact_if_delayed','')}"
        )
    # Risk
    if "risk" in x:
        return (
            f"<strong>{x.get('risk','')}</strong><br/>"
            f"Impact: {x.get('potential_impact','')}<br/>"
            f"Mitigation: {x.get('mitigation_strategy','')}<br/>"
            f"<em>Owner: {x.get('owner','')}</em>"
        )
    # Out-of-scope group
    if "phase_name" in x and "exclusions" in x:
        inner = "".join(f"<li>{e}</li>" for e in x.get("exclusions", []))
        return f"<strong>{x['phase_name']}</strong><ul>{inner}</ul>"
    return str(x)


def format_list_html(items):
    if not items:
        return "None"
    lis = "".join([f"<li class='sow-list-item'>{_item_to_html(x)}</li>" for x in items])
    return f"<ul style='margin-top: 0.5rem;'>{lis}</ul>"

def format_phases_html(phases):
    if not phases:
        return "None"
    html = ""
    for p in phases:
        html += f"""
        <div style="margin-bottom: 1rem; border-bottom: 1px solid var(--border-color); padding-bottom: 1rem;">
            <strong>{p.get('phase_name', 'Phase')} ({p.get('estimated_duration', 'TBD')})</strong><br/>
            {p.get('description', '')}
        </div>
        """
    return html

def render_validation_banner(response_json: Dict[str, Any]):
    """Surface the validator agent's verdict above the generated SOW.

    A SOW that failed fact-checking must never look the same as one that passed.
    """
    if not isinstance(response_json, dict):
        return

    passed = response_json.get("validation_passed")
    notes = response_json.get("validation_notes") or ""
    issues = response_json.get("validation_issues") or []
    skipped = response_json.get("validation_skipped")

    if skipped:
        st.warning(
            "**Not fact-checked** — the validator agent failed to run, so this SOW "
            "has not been verified against the transcript. Review it manually.\n\n"
            f"{notes}"
        )
    elif passed is False:
        st.error(
            "**Validation failed** — the validator agent found claims that are not "
            "grounded in the transcript or past projects. Do not send this to a client "
            "without review."
        )
    elif passed is True:
        st.success("**Validated** — no critical grounding issues found.")

    if issues:
        with st.expander(f"Validator findings ({len(issues)})", expanded=passed is False):
            for issue in issues:
                if not isinstance(issue, dict):
                    st.markdown(f"- {issue}")
                    continue
                severity = issue.get("severity", "MINOR")
                marker = "🛑" if severity == "CRITICAL" else "⚠️"
                st.markdown(
                    f"{marker} **{severity} · {issue.get('criterion', '')}** — "
                    f"`{issue.get('field', '')}`  \n{issue.get('detail', '')}"
                )
    elif notes and passed is True:
        with st.expander("Validator report", expanded=False):
            st.markdown(notes)


def render_output_section():
    if not st.session_state.generated_sow:
        return
        
    sow_data = extract_sow_details(st.session_state.generated_sow)

    render_validation_banner(st.session_state.generated_sow)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(make_detail_card("PROJECT NAME", sow_data["project_name"]), unsafe_allow_html=True)
    with col2:
        st.markdown(make_detail_card("DOMAIN", sow_data["domain"]), unsafe_allow_html=True)
        
    if sow_data.get("project_background"):
        st.markdown(make_detail_card("PROJECT BACKGROUND", sow_data["project_background"]), unsafe_allow_html=True)
        
    if sow_data.get("phases"):
        st.markdown(make_detail_card("IMPLEMENTATION PHASES", format_phases_html(sow_data["phases"])), unsafe_allow_html=True)
        
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(make_detail_card("DELIVERABLES", format_list_html(sow_data["deliverables"])), unsafe_allow_html=True)
        st.markdown(make_detail_card("OUT OF SCOPE", format_list_html(sow_data["out_of_scope"])), unsafe_allow_html=True)
        st.markdown(make_detail_card("TEAM STRUCTURE", format_list_html(sow_data["team_structure"])), unsafe_allow_html=True)
        
    with col_b:
        st.markdown(make_detail_card("TECH STACK", format_list_html(sow_data["tech_stack"])), unsafe_allow_html=True)
        st.markdown(make_detail_card("ASSUMPTIONS", format_list_html(sow_data["assumptions"])), unsafe_allow_html=True)
        st.markdown(make_detail_card("DEPENDENCIES", format_list_html(sow_data["dependencies"])), unsafe_allow_html=True)
        st.markdown(make_detail_card("RISKS", format_list_html(sow_data["risks"])), unsafe_allow_html=True)
        
    # Serialized once here so the export buttons below do not depend on the
    # expander block having executed.
    raw_json = json.dumps(st.session_state.generated_sow, indent=2)

    # JSON Expander & Copy Button
    with st.expander("Raw API Response", expanded=False):
        st.markdown(f"""
        <textarea id="json-clipboard-buffer" style="position: absolute; left: -9999px;">{raw_json}</textarea>
        <button onclick="navigator.clipboard.writeText(document.getElementById('json-clipboard-buffer').value)" class="custom-copy-btn">📋 Copy JSON Response</button>
        """, unsafe_allow_html=True)
        st.code(raw_json, language="json")
        
    st.divider()
    st.subheader("Export Artifacts")
    dl_col1, dl_col2, dl_col3 = st.columns(3)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with dl_col1:
        st.download_button(
            "Download as JSON",
            data=raw_json,
            file_name=f"sow_{timestamp}.json",
            mime="application/json",
            use_container_width=True
        )
    with dl_col2:
        st.download_button(
            "Download as Text",
            data=generate_plaintext_sow(sow_data),
            file_name=f"sow_{timestamp}.txt",
            mime="text/plain",
            use_container_width=True
        )
    with dl_col3:
        st.download_button(
            "Download as DOCX",
            data=generate_docx_sow(sow_data),
            file_name=f"sow_{timestamp}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True
        )

def main():
    inject_css()
    render_header()
    render_sidebar()

    # Transcript section
    st.markdown(
        """
        <div class="transcript-section">
            <span class="transcript-label">Client Meeting Transcript</span>
            <span class="transcript-hint">
                Paste the full meeting or discovery call transcript.
                Minimum 50 characters, maximum 10,000.
            </span>
        </div>
        """,
        unsafe_allow_html=True
    )
    transcript = st.text_area(
        "Client Transcript",
        height=240,
        placeholder="Developer: We need an ecommerce platform with B2B and B2C portals...\nClient: Yes, and it needs to integrate with our NetSuite ERP...",
        label_visibility="collapsed"
    )

    btn_col1, btn_col2 = st.columns([5, 1])
    with btn_col1:
        generate = st.button("Generate SOW", type="primary", use_container_width=True)
    with btn_col2:
        clear = st.button("Reset", type="secondary", use_container_width=True)
        
    if clear:
        st.session_state.generated_sow = None
        st.session_state.last_error = None
        st.session_state.validation_error = None
        st.rerun()
        
    if generate:
        st.session_state.validation_error = None
        st.session_state.last_error = None
        
        if not transcript.strip():
            st.session_state.validation_error = "⚠️ Transcript cannot be empty. Please provide a transcript to generate SOW."
        elif len(transcript) < 50:
            st.session_state.validation_error = "⚠️ Transcript is too short. Please provide at least 50 characters."
        elif len(transcript) > 10000:
            st.session_state.validation_error = "⚠️ Transcript is too long. Please keep it under 10,000 characters."
        else:
            with st.spinner("⏳ Generating SOW..."):
                resp = call_generate_sow_api(transcript, st.session_state.api_url)
                if resp:
                    st.session_state.generated_sow = resp
                    st.session_state.sow_counter += 1
                    st.session_state.last_sow_time = datetime.now().strftime("%H:%M:%S")
                    # Only celebrate a SOW that actually passed fact-checking.
                    if resp.get("validation_passed") and not resp.get("validation_skipped"):
                        st.balloons()
                    
    if st.session_state.validation_error:
        st.warning(st.session_state.validation_error)
        
    if st.session_state.last_error:
        st.error(st.session_state.last_error)
        
    render_output_section()

if __name__ == "__main__":
    main()
