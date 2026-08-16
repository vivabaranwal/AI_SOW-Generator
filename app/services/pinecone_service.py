from functools import lru_cache

from pinecone import Pinecone

from app.core.config import PINECONE_API_KEY, PINECONE_INDEX_NAME


@lru_cache(maxsize=4)
def get_pinecone_index(index_name: str = PINECONE_INDEX_NAME):
    """Return a cached Pinecone index handle.

    Cached so a new client/TLS handshake is not created per request.
    """
    pc = Pinecone(api_key=PINECONE_API_KEY)
    return pc.Index(index_name)
