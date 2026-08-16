import os
from dotenv import load_dotenv

# Load env variables from root directory
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(dotenv_path=os.path.join(base_dir, ".env"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")

# ── Model / infra configuration ───────────────────────────────────────────────
# Kept in one place so the model can be swapped without touching node logic.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001")
EMBEDDING_DIMENSIONS = int(os.getenv("EMBEDDING_DIMENSIONS", "768"))
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "brainvire-past-projects")

# Google Chat bot: shared-secret check on the inbound webhook.
GOOGLE_CHAT_AUDIENCE = os.getenv("GOOGLE_CHAT_AUDIENCE", "")
GOOGLE_CHAT_VERIFY = os.getenv("GOOGLE_CHAT_VERIFY", "true").lower() != "false"

# Google Chat drops the connection after ~30s. The pipeline routinely takes
# longer, so the webhook acknowledges immediately and the finished SOW is posted
# back asynchronously via the Chat REST API, which needs a service account key.
GOOGLE_CHAT_ASYNC = os.getenv("GOOGLE_CHAT_ASYNC", "true").lower() != "false"
GOOGLE_CHAT_SA_KEY = os.getenv("GOOGLE_CHAT_SA_KEY", "")


def require_keys() -> list[str]:
    """Return the names of any required secrets that are missing."""
    missing = []
    if not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    if not PINECONE_API_KEY:
        missing.append("PINECONE_API_KEY")
    return missing
