import sys
import os

# Resolve paths relative to this file
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import html
import json
import time
from datetime import datetime
from typing import Any, Dict
from urllib.parse import urlsplit

import requests
import streamlit as st

from app.services.document_service import generate_docx_sow, generate_plaintext_sow

LOGO_PATH = os.path.join(SCRIPT_DIR, "../assets/brainvire_logo.png")
ICON_PATH = os.path.join(SCRIPT_DIR, "../assets/brainvire_icon.png")

SAMPLES = {
    "Shopify B2B": "transcript_1.txt",
    "HR portal": "transcript_2.txt",
    "Event tickets": "transcript_3.txt",
}
MIN_CHARS, MAX_CHARS = 50, 10_000
WAKE_SECONDS = 90
LOCAL_BACKEND = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="AI SOW Generator | Brainvire",
    page_icon=ICON_PATH,
    layout="wide",
    initial_sidebar_state="expanded"
)


def configured_backend_url() -> str:
    """BACKEND_API_URL from Streamlit secrets, then the environment, else ""."""
    try:
        url = str(st.secrets["BACKEND_API_URL"])
    except (KeyError, FileNotFoundError):  # no such key, or no secrets file
        url = os.getenv("BACKEND_API_URL", "")
    url = url.strip().rstrip("/")
    if not url:
        return ""
    if "://" not in url:
        url = f"https://{url}"
    # A hosted backend is always HTTPS; a redirect would also turn POST into GET.
    if url.startswith("http://") and urlsplit(url).hostname not in {"localhost", "127.0.0.1"}:
        url = "https://" + url[len("http://"):]
    return url


CONFIGURED_BACKEND = configured_backend_url()

if "theme" not in st.session_state:
    st.session_state.theme = "light"
if "api_url" not in st.session_state:
    st.session_state.api_url = CONFIGURED_BACKEND or LOCAL_BACKEND
if "generated_sow" not in st.session_state:
    st.session_state.generated_sow = None
if "sow_counter" not in st.session_state:
    st.session_state.sow_counter = 0
if "last_sow_time" not in st.session_state:
    st.session_state.last_sow_time = ""
if "validation_error" not in st.session_state:
    st.session_state.validation_error = None
if "transcript" not in st.session_state:
    st.session_state.transcript = ""
if "backend_ready" not in st.session_state:
    st.session_state.backend_ready = False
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
                fact-checked SOW in a minute or two.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

def check_health(url):
    try:
        res = requests.get(f"{url.rstrip('/')}/health", timeout=10.0)
        # Read the body too: while a free Render service wakes up, its proxy can
        # answer 200 with a placeholder HTML page.
        return res.status_code == 200 and res.json().get("status") == "healthy"
    except (requests.RequestException, ValueError):
        return False


def wait_for_backend(url) -> bool:
    """Poll the API for up to WAKE_SECONDS, telling the visitor why they wait."""
    if st.session_state.backend_ready:
        return True
    deadline = time.monotonic() + WAKE_SECONDS
    with st.spinner("Waking up the server, this can take up to a minute on the free tier"):
        while True:
            if check_health(url):
                st.session_state.backend_ready = True
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(3)


@st.cache_data(ttl=15, show_spinner=False)
def fetch_status(url) -> dict:
    try:
        res = requests.get(f"{url.rstrip('/')}/api/status", timeout=10.0)
        return res.json() if res.status_code == 200 else {}
    except (requests.RequestException, ValueError):
        return {}


def render_setup_notices(status: dict):
    """Say what is missing on the server, before the visitor hits an error."""
    keys = status.get("keys") or {}
    if keys.get("GEMINI_API_KEY") is False:
        st.error("The server has no GEMINI_API_KEY yet, so it cannot generate a SOW. "
                 "Add it to the API service's environment variables.")
    seeding = (status.get("seeding") or {}).get("state")
    if keys.get("PINECONE_API_KEY") is False:
        st.warning("The server has no PINECONE_API_KEY, so SOWs are drafted from the "
                   "transcript alone, without past projects.")
    elif seeding == "running":
        st.info("Past projects are still loading. SOWs generated in the next minute may "
                "rely on the transcript alone.")
    elif seeding == "failed":
        st.warning("Past projects could not be loaded, so SOWs may rely on the transcript alone.")


def render_sidebar():
    with st.sidebar:
        # Brand block — logo image from assets path
        if os.path.exists(LOGO_PATH):
            st.image(LOGO_PATH, width="stretch")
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
            if st.button("Light", width="stretch"):
                st.session_state.theme = "light"
                st.rerun()
        with theme_col2:
            if st.button("Dark", width="stretch"):
                st.session_state.theme = "dark"
                st.rerun()

        with st.expander("Advanced", expanded=False):
            # A public deployment pins the URL: letting visitors edit it would let
            # them make this server send requests to any address they choose.
            url = st.text_input(
                "Backend URL",
                value=st.session_state.api_url,
                disabled=bool(CONFIGURED_BACKEND),
                help="Set by BACKEND_API_URL." if CONFIGURED_BACKEND else None,
            )
            if not CONFIGURED_BACKEND and url != st.session_state.api_url:
                st.session_state.api_url = url
                st.session_state.backend_ready = False

            if st.button("Check Health", width="stretch"):
                if check_health(st.session_state.api_url):
                    st.success("API is reachable")
                else:
                    st.error("Cannot reach API")


def render_session_stats():
    """Drawn last, so a SOW generated in this run is already counted."""
    with st.sidebar:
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
                    **p,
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
        res = requests.post(url, json={"transcript": transcript}, timeout=300.0)
        if res.status_code == 200:
            return res.json()

        try:
            body = res.json()
            err, code = body.get("detail", ""), body.get("code", "")
        except (ValueError, AttributeError):  # an HTML error page from the host's proxy
            err, code = "The server did not answer properly. Please try again in a minute.", ""

        if code == "quota_exceeded":
            # Quota exhaustion is not a bug — say so plainly.
            st.session_state.last_error = f"🚦 **Gemini API quota reached**\n\n{err}"
        elif res.status_code == 429:
            st.session_state.last_error = f"🚦 **Slow down a little**\n\n{err}"
        elif code == "not_configured":
            st.session_state.last_error = f"🔧 **The server is not set up yet**\n\n{err}"
        else:
            st.session_state.last_error = f"❌ {err} (HTTP {res.status_code})"
    except requests.exceptions.Timeout:
        st.session_state.last_error = (
            "⏱️ Request timed out after 5 minutes. Please try again."
        )
    except requests.exceptions.ConnectionError:
        st.session_state.backend_ready = False  # it may have gone back to sleep
        st.session_state.last_error = "🔌 Cannot reach the server. Please try again in a minute."
    except (requests.RequestException, ValueError):
        st.session_state.last_error = "❌ The server sent an unreadable answer. Please try again."
    return None

def esc(value) -> str:
    """Escape model or visitor text before it goes into any HTML string."""
    return html.escape(str(value)).replace("\n", "<br/>")


def make_detail_card(title, content):
    """Build a card. *content* must already be escaped HTML."""
    return f"""
    <div class="sow-card">
        <div class="sow-card-title">{title}</div>
        <div class="sow-card-content">{content}</div>
    </div>
    """

def _item_to_html(x):
    """Render a list entry that may be a plain string or a structured row."""
    if not isinstance(x, dict):
        return esc(x)

    def f(key, default=""):
        return esc(x.get(key) or default)

    # Team role
    if "role" in x:
        return f"<strong>{f('role')}</strong> — {f('responsibilities')}"
    # Dependency
    if "dependency" in x:
        return (
            f"<strong>{f('dependency')}</strong><br/>"
            f"<em>{f('responsibility', 'Client')}</em> · {f('impact_if_delayed')}"
        )
    # Risk
    if "risk" in x:
        return (
            f"<strong>{f('risk')}</strong><br/>"
            f"Impact: {f('potential_impact')}<br/>"
            f"Mitigation: {f('mitigation_strategy')}<br/>"
            f"<em>Owner: {f('owner')}</em>"
        )
    # Workstream
    if "workstream" in x:
        inner = "".join(f"<li>{esc(d)}</li>" for d in x.get("deliverables") or [])
        return f"<strong>{f('workstream')}</strong><ul>{inner}</ul>"
    # Out-of-scope group
    if "phase_name" in x and "exclusions" in x:
        inner = "".join(f"<li>{esc(e)}</li>" for e in x.get("exclusions") or [])
        return f"<strong>{f('phase_name')}</strong><ul>{inner}</ul>"
    return esc(x)


def format_list_html(items):
    if not items:
        return "None"
    lis = "".join([f"<li class='sow-list-item'>{_item_to_html(x)}</li>" for x in items])
    return f"<ul style='margin-top: 0.5rem;'>{lis}</ul>"

def format_phases_html(phases):
    if not phases:
        return "None"
    out = ""
    for p in phases:
        out += f"""
        <div style="margin-bottom: 1rem; border-bottom: 1px solid var(--border-color); padding-bottom: 1rem;">
            <strong>{esc(p.get('phase_name') or 'Phase')} ({esc(p.get('estimated_duration') or 'TBD')})</strong><br/>
            {esc(p.get('description', ''))}
        </div>
        """
    return out

def render_validation_banner(response_json: Dict[str, Any]):
    """Surface the validator agent's verdict above the generated SOW.

    A SOW that failed fact-checking must never look the same as one that passed.
    """
    passed = response_json.get("validation_passed")
    notes = response_json.get("validation_notes") or ""
    issues = [i for i in response_json.get("validation_issues") or [] if isinstance(i, dict)]

    if response_json.get("validation_skipped") or passed is None:
        st.warning(
            "**Not fact-checked** — the validator could not review this SOW. "
            "Check it yourself before sending it to a client."
        )
        if notes:
            st.html(make_detail_card("WHY", esc(notes)))
        return

    if passed:
        extra = f" {len(issues)} minor note(s) below." if issues else ""
        st.success(f"**Passed fact-check** — no critical grounding issues found.{extra}")
    else:
        st.error(
            f"**Flagged** — the validator found {len(issues)} issue(s), including claims "
            "that are not in the transcript or past projects. Do not send this to a "
            "client without review."
        )

    if issues:
        rows = "".join(
            f"<li class='sow-list-item'>{'🛑' if i.get('severity') == 'CRITICAL' else '⚠️'} "
            f"<strong>{esc(i.get('severity', 'MINOR'))} · {esc(i.get('criterion', ''))}</strong> "
            f"in <code>{esc(i.get('field', ''))}</code><br/>{esc(i.get('detail', ''))}</li>"
            for i in issues
        )
        st.html(make_detail_card("VALIDATOR FINDINGS", f"<ul>{rows}</ul>"))
    elif notes:
        st.html(make_detail_card("VALIDATOR REPORT", esc(notes)))


def render_output_section():
    if not st.session_state.generated_sow:
        return

    sow_data = extract_sow_details(st.session_state.generated_sow)

    render_validation_banner(st.session_state.generated_sow)

    col1, col2 = st.columns(2)
    with col1:
        st.html(make_detail_card("PROJECT NAME", esc(sow_data["project_name"])))
    with col2:
        st.html(make_detail_card("DOMAIN", esc(sow_data["domain"])))
        
    if sow_data.get("project_background"):
        st.html(make_detail_card("PROJECT BACKGROUND", esc(sow_data["project_background"])))
        
    if sow_data.get("phases"):
        st.html(make_detail_card("IMPLEMENTATION PHASES", format_phases_html(sow_data["phases"])))
        
    col_a, col_b = st.columns(2)
    with col_a:
        st.html(make_detail_card("DELIVERABLES", format_list_html(sow_data["deliverables"] or sow_data.get("workstream_deliverables"))))
        st.html(make_detail_card("OUT OF SCOPE", format_list_html(sow_data["out_of_scope"])))
        st.html(make_detail_card("TEAM STRUCTURE", format_list_html(sow_data["team_structure"])))
        
    with col_b:
        st.html(make_detail_card("TECH STACK", format_list_html(sow_data["tech_stack"])))
        st.html(make_detail_card("ASSUMPTIONS", format_list_html(sow_data["assumptions"])))
        st.html(make_detail_card("DEPENDENCIES", format_list_html(sow_data["dependencies"])))
        st.html(make_detail_card("RISKS", format_list_html(sow_data["risks"])))
        
    # Serialized once here so the export buttons below do not depend on the
    # expander block having executed.
    raw_json = json.dumps(st.session_state.generated_sow, indent=2)

    with st.expander("Raw API Response", expanded=False):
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
            width="stretch"
        )
    with dl_col2:
        st.download_button(
            "Download as Text",
            data=generate_plaintext_sow(sow_data),
            file_name=f"sow_{timestamp}.txt",
            mime="text/plain",
            width="stretch"
        )
    with dl_col3:
        st.download_button(
            "Download as DOCX",
            data=generate_docx_sow(sow_data),
            file_name=f"sow_{timestamp}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            width="stretch"
        )

def load_sample(filename: str):
    with open(os.path.join(ROOT_DIR, "data", "transcripts", filename), encoding="utf-8") as fh:
        st.session_state.transcript = fh.read().strip()


def reset():
    st.session_state.transcript = ""
    st.session_state.generated_sow = None
    st.session_state.last_error = None
    st.session_state.validation_error = None


def main():
    inject_css()
    render_header()
    render_sidebar()

    if not wait_for_backend(st.session_state.api_url):
        st.error("The server did not wake up in time. It may still be starting.")
        st.button("Try again", type="primary")  # a click reruns the page and polls again
        render_output_section()
        render_session_stats()
        return

    render_setup_notices(fetch_status(st.session_state.api_url))

    # Transcript section
    st.html(
        """
        <div class="transcript-section">
            <span class="transcript-label">Client Meeting Transcript</span>
            <span class="transcript-hint">
                Paste the full meeting or discovery call transcript, or load a sample transcript.
                Minimum 50 characters, maximum 10,000.
            </span>
        </div>
        """
    )
    for col, (label, filename) in zip(st.columns(len(SAMPLES)), SAMPLES.items()):
        col.button(f"Load sample: {label}", on_click=load_sample, args=(filename,), width="stretch")

    st.text_area(
        "Client Transcript",
        key="transcript",
        height=240,
        max_chars=MAX_CHARS,
        placeholder="Developer: We need an ecommerce platform with B2B and B2C portals...\nClient: Yes, and it needs to integrate with our NetSuite ERP...",
        label_visibility="collapsed"
    )
    transcript = st.session_state.transcript.strip()

    btn_col1, btn_col2 = st.columns([5, 1])
    with btn_col1:
        generate = st.button("Generate SOW", type="primary", width="stretch")
    with btn_col2:
        st.button("Reset", type="secondary", on_click=reset, width="stretch")

    if generate:
        st.session_state.validation_error = None
        st.session_state.last_error = None

        if not transcript:
            st.session_state.validation_error = "⚠️ Transcript cannot be empty. Paste one or load a sample."
        elif len(transcript) < MIN_CHARS:
            st.session_state.validation_error = f"⚠️ Transcript is too short. Please provide at least {MIN_CHARS} characters."
        else:
            # Drop the old result so a failure is never shown next to a stale SOW.
            st.session_state.generated_sow = None
            with st.spinner("⏳ Drafting the SOW and fact-checking it. This usually takes one to two minutes."):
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
    render_session_stats()

if __name__ == "__main__":
    main()
