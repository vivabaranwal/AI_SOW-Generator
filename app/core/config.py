"""Central configuration. Every value and secret comes from the environment."""

import logging
import os

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# The host (Render) injects PORT. Read it before .env is loaded: older local .env
# files used PORT for the Streamlit port, which must not move the API.
_HOST_PORT = os.getenv("PORT")

base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(dotenv_path=os.path.join(base_dir, ".env"))


def env_flag(name: str, default: bool) -> bool:
    """Read a boolean env var; unset or blank means *default*."""
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default


# ── Secrets ───────────────────────────────────────────────────────────────────
GEMINI_API_KEY = _env("GEMINI_API_KEY")
PINECONE_API_KEY = _env("PINECONE_API_KEY")

# ── Model / infra configuration ───────────────────────────────────────────────
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-2.5-flash")
# Used only if Gemini answers "model not found" for GEMINI_MODEL.
GEMINI_FALLBACK_MODEL = _env("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODEL = _env("EMBEDDING_MODEL", "models/gemini-embedding-001")
EMBEDDING_DIMENSIONS = int(_env("EMBEDDING_DIMENSIONS", "768"))
PINECONE_INDEX_NAME = _env("PINECONE_INDEX_NAME", "brainvire-past-projects")
AUTO_SEED = env_flag("AUTO_SEED", True)

# ── Server ────────────────────────────────────────────────────────────────────
HOST = _env("HOST_API", "0.0.0.0")
PORT = int(_HOST_PORT or _env("PORT_API", "8000"))
ENABLE_NGROK = env_flag("ENABLE_NGROK", False)
ENABLE_DOCS = env_flag("ENABLE_DOCS", False)
# Render sets RENDER=true. Behind its Cloudflare edge the visitor's address is in
# CF-Connecting-IP; anywhere else that header is client-controlled and ignored.
TRUST_PROXY_HEADERS = env_flag("TRUST_PROXY_HEADERS", env_flag("RENDER", False))

# ── Abuse limits ──────────────────────────────────────────────────────────────
MAX_BODY_BYTES = int(_env("MAX_BODY_BYTES", str(256 * 1024)))
RATE_LIMIT_GENERATE = _env("RATE_LIMIT_GENERATE", "5/minute")
# Across all visitors, so many IPs together cannot burn the Gemini quota as fast.
RATE_LIMIT_GENERATE_GLOBAL = _env("RATE_LIMIT_GENERATE_GLOBAL", "15/minute")
RATE_LIMIT_DOCX = _env("RATE_LIMIT_DOCX", "20/minute")
RATE_LIMIT_STATUS = _env("RATE_LIMIT_STATUS", "60/minute")
RATE_LIMIT_CHAT = _env("RATE_LIMIT_CHAT", "30/minute")


def parse_origins(raw: str) -> list[str]:
    """Split ALLOWED_ORIGINS on commas; a wildcard is refused, not honoured."""
    origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    if any("*" in o for o in origins):
        logger.warning("ALLOWED_ORIGINS contains a wildcard; ignoring that entry.")
    return [o for o in origins if "*" not in o]


ALLOWED_ORIGINS = parse_origins(_env("ALLOWED_ORIGINS", "http://localhost:8501"))

# ── Google Chat bot (optional) ────────────────────────────────────────────────
CHAT_BOT_ENABLED = env_flag("CHAT_BOT_ENABLED", False)
GOOGLE_CHAT_AUDIENCE = _env("GOOGLE_CHAT_AUDIENCE")
GOOGLE_CHAT_VERIFY = env_flag("GOOGLE_CHAT_VERIFY", True)

# Google Chat drops the connection after ~30s. The pipeline routinely takes
# longer, so the webhook acknowledges immediately and the finished SOW is posted
# back asynchronously via the Chat REST API, which needs a service account key.
GOOGLE_CHAT_ASYNC = env_flag("GOOGLE_CHAT_ASYNC", True)
GOOGLE_CHAT_SA_KEY = _env("GOOGLE_CHAT_SA_KEY")


def require_keys() -> list[str]:
    """Return the names of any required secrets that are missing."""
    missing = []
    if not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    if not PINECONE_API_KEY:
        missing.append("PINECONE_API_KEY")
    return missing
