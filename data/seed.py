"""Seed the Pinecone vector store with Brainvire's past project profiles.

Run once before starting the API:
    python -m data.seed
"""

import json
import os
import sys

# Allow running as a plain script from anywhere.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from pinecone import Pinecone, ServerlessSpec

from app.core.config import (
    EMBEDDING_DIMENSIONS,
    PINECONE_API_KEY,
    PINECONE_INDEX_NAME,
    require_keys,
)
from app.services.embedding_service import get_embeddings

BATCH_SIZE = 50


def main() -> None:
    missing = require_keys()
    if missing:
        raise SystemExit(f"Missing required environment variables: {', '.join(missing)}")

    pc = Pinecone(api_key=PINECONE_API_KEY)
    embeddings = get_embeddings()

    if PINECONE_INDEX_NAME not in pc.list_indexes().names():
        print(f"Creating index '{PINECONE_INDEX_NAME}' ({EMBEDDING_DIMENSIONS}d, cosine)...")
        pc.create_index(
            name=PINECONE_INDEX_NAME,
            dimension=EMBEDDING_DIMENSIONS,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
    else:
        print(f"Index '{PINECONE_INDEX_NAME}' already exists.")

    index = pc.Index(PINECONE_INDEX_NAME)

    projects_path = os.path.join(SCRIPT_DIR, "seed_data", "dummy_projects.json")
    with open(projects_path, "r", encoding="utf-8") as fh:
        projects = json.load(fh)

    print(f"Embedding {len(projects)} project profiles...")

    vectors = []
    for idx, proj in enumerate(projects):
        combined_text = (
            f"Project: {proj['project_name']}. "
            f"Domain: {proj['domain']}. "
            f"Tech Stack: {', '.join(proj['tech_stack'])}. "
            f"Features: {', '.join(proj['core_features'])}."
        )
        vectors.append(
            {
                "id": f"proj_{idx}",
                "values": embeddings.embed_query(combined_text),
                "metadata": {"text": combined_text, "project_name": proj["project_name"]},
            }
        )

    # Upsert in batches to stay under Pinecone's request size limit.
    for start in range(0, len(vectors), BATCH_SIZE):
        batch = vectors[start : start + BATCH_SIZE]
        index.upsert(vectors=batch)
        print(f"  upserted {start + len(batch)}/{len(vectors)}")

    print(f"Successfully seeded '{PINECONE_INDEX_NAME}' with {len(vectors)} projects.")


if __name__ == "__main__":
    main()
