"""Manual diagnostic: verify the Pinecone index returns sensible matches.

Not a pytest test — run it by hand after seeding to sanity-check retrieval:

    python -m scripts.check_retrieval
    python -m scripts.check_retrieval "your own query here"
"""

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.core.config import PINECONE_INDEX_NAME
from app.services.embedding_service import get_embeddings
from app.services.pinecone_service import get_pinecone_index

DEFAULT_QUERY = "We need a Shopify B2C/B2B dealer portal integrated with NetSuite ERP."


def main() -> None:
    query = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_QUERY

    embeddings = get_embeddings()
    index = get_pinecone_index()

    print(f"Index : {PINECONE_INDEX_NAME}")
    print(f"Query : {query}\n")

    results = index.query(
        vector=embeddings.embed_query(query), top_k=3, include_metadata=True
    )

    matches = results.get("matches") or []
    if not matches:
        print("No matches found. Run `python -m data.seed` to populate the index.")
        return

    for rank, match in enumerate(matches, 1):
        meta = match.get("metadata") or {}
        print(f"{rank}. score={match['score']:.4f}  {meta.get('project_name', '?')}")
        print(f"   {meta.get('text', '')}\n")


if __name__ == "__main__":
    main()
