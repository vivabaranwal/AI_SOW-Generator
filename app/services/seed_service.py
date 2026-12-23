"""Create and fill the Pinecone index of past projects.

Used by `python -m data.seed` and, when AUTO_SEED is on, by a background thread
at API startup. Vector IDs are fixed, so running it again overwrites the same
records instead of adding duplicates.
"""

import json
import logging
import os
import time

from pinecone import Pinecone, ServerlessSpec

from app.core import config
from app.services.embedding_service import get_embeddings
from app.services.pinecone_service import get_pinecone_index

logger = logging.getLogger(__name__)

PROJECTS_PATH = os.path.join(config.base_dir, "data", "seed_data", "dummy_projects.json")
RETRY_DELAYS = (10, 30)  # seconds; three attempts in all

# state: idle | disabled | skipped | running | done | failed
_status = {"state": "idle", "detail": "Not started."}


def seeding_status() -> dict:
    return dict(_status)


def _set(state: str, detail: str) -> None:
    global _status
    _status = {"state": state, "detail": detail}
    logger.info("Seeding %s: %s", state, detail)


def ensure_index(pc: Pinecone) -> bool:
    """Make sure the index exists at the right dimension. True if it was created."""
    name = config.PINECONE_INDEX_NAME
    if pc.has_index(name):
        found = pc.describe_index(name).dimension
        if found == config.EMBEDDING_DIMENSIONS:
            return False
        logger.warning(
            "Index '%s' has dimension %s but embeddings use %s; deleting and recreating it.",
            name, found, config.EMBEDDING_DIMENSIONS,
        )
        pc.delete_index(name)

    logger.info("Creating index '%s' (%sd, cosine).", name, config.EMBEDDING_DIMENSIONS)
    pc.create_index(  # returns once the index is ready, or raises on timeout
        name=name,
        dimension=config.EMBEDDING_DIMENSIONS,
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        timeout=180,
    )
    # A cached handle would still point at the deleted index's host.
    get_pinecone_index.cache_clear()
    return True


def _project_text(proj: dict) -> str:
    return (
        f"Project: {proj['project_name']}. "
        f"Domain: {proj['domain']}. "
        f"Tech Stack: {', '.join(proj['tech_stack'])}. "
        f"Features: {', '.join(proj['core_features'])}."
    )


def seed_index(only_if_empty: bool = False) -> int:
    """Embed and upsert every seed project. Returns how many were written."""
    pc = Pinecone(api_key=config.PINECONE_API_KEY)
    created = ensure_index(pc)
    index = pc.Index(config.PINECONE_INDEX_NAME)

    if only_if_empty and not created:
        if index.describe_index_stats().total_vector_count:
            return 0

    with open(PROJECTS_PATH, encoding="utf-8") as fh:
        projects = json.load(fh)

    texts = [_project_text(p) for p in projects]
    vectors = get_embeddings().embed_documents(texts)
    index.upsert(
        vectors=[
            {
                "id": f"proj_{i}",
                "values": values,
                "metadata": {"text": text, "project_name": proj["project_name"]},
            }
            for i, (proj, text, values) in enumerate(zip(projects, texts, vectors, strict=True))
        ]
    )
    return len(projects)


def auto_seed() -> None:
    """Startup entry point: never raises, records the outcome for /api/status."""
    if not config.AUTO_SEED:
        return _set("disabled", "AUTO_SEED is off.")
    missing = config.require_keys()
    if missing:
        return _set("skipped", f"Missing {', '.join(missing)}.")

    _set("running", "Checking the index and loading past projects.")
    for attempt, delay in enumerate((*RETRY_DELAYS, None), 1):
        try:
            count = seed_index(only_if_empty=True)
        except Exception:
            logger.exception("Seeding attempt %d failed", attempt)
            if delay is None:
                return _set("failed", "Could not load past projects. See the server log.")
            time.sleep(delay)
        else:
            return _set("done", f"Loaded {count} past projects." if count else "Index already has data.")
