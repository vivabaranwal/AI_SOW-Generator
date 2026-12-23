import logging

from app.core.config import PINECONE_API_KEY
from app.services.embedding_service import get_embeddings
from app.services.pinecone_service import get_pinecone_index

logger = logging.getLogger(__name__)


def retrieve_relevant_projects(query: str, top_k: int = 2) -> str:
    """Embed *query* and return the text of the top_k most similar past projects.

    Returns an empty string if the vector store is unreachable — the pipeline is
    expected to degrade to transcript-only extraction rather than fail outright.
    """
    if not PINECONE_API_KEY:
        logger.warning("PINECONE_API_KEY is not set; continuing without past-project context")
        return ""

    try:
        embeddings = get_embeddings()
        index = get_pinecone_index()
        query_vector = embeddings.embed_query(query)
        results = index.query(vector=query_vector, top_k=top_k, include_metadata=True)
    except Exception:
        logger.exception("Vector retrieval failed; continuing without past-project context")
        return ""

    context_parts = []
    for match in results.get("matches") or []:
        text = (match.get("metadata") or {}).get("text")
        if text:
            context_parts.append(text)

    return "\n\n".join(context_parts)
