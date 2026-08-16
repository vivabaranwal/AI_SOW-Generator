from functools import lru_cache

from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, GEMINI_API_KEY


@lru_cache(maxsize=1)
def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    """Return a cached embeddings client.

    Cached because the pipeline previously rebuilt this client on every request.
    """
    return GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL,
        google_api_key=GEMINI_API_KEY,
        output_dimensionality=EMBEDDING_DIMENSIONS,
    )
