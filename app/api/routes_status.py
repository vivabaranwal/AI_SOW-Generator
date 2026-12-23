"""Deployment status, so a missing key or an empty index is visible at a glance."""

import logging
import time

from fastapi import APIRouter, Request

from app.core import config
from app.core.security import limiter
from app.services.model_service import active_model, model_listed
from app.services.pinecone_service import get_pinecone_index
from app.services.seed_service import seeding_status

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["status"])

COUNT_TTL_SECONDS = 15
_count_cache: tuple[float, int | None] = (float("-inf"), None)


def vector_count() -> int | None:
    """Vectors in the index, or None if unknown. Cached: this route is public."""
    global _count_cache
    if not config.PINECONE_API_KEY:
        return None
    if time.monotonic() - _count_cache[0] < COUNT_TTL_SECONDS:
        return _count_cache[1]
    try:
        count = get_pinecone_index().describe_index_stats().total_vector_count
    except Exception as exc:
        logger.warning("Could not read index stats: %s", type(exc).__name__)
        count = None
    _count_cache = (time.monotonic(), count)
    return count


@router.get("/status")
@limiter.limit(lambda: config.RATE_LIMIT_STATUS)
def status(request: Request):
    return {
        "model": active_model(),
        "model_listed": model_listed(),
        "keys": {
            "GEMINI_API_KEY": bool(config.GEMINI_API_KEY),
            "PINECONE_API_KEY": bool(config.PINECONE_API_KEY),
        },
        "index": {"name": config.PINECONE_INDEX_NAME, "vector_count": vector_count()},
        "seeding": seeding_status(),
    }
