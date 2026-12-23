"""Seed the Pinecone vector store with Brainvire's past project profiles.

The API does this by itself at startup when the index is missing or empty. Run it
by hand to push changes to data/seed_data/dummy_projects.json:

    python -m data.seed
"""

import logging
import os
import sys

# Allow running as a plain script from anywhere.
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.core.config import PINECONE_INDEX_NAME, require_keys
from app.services.seed_service import seed_index


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    missing = require_keys()
    if missing:
        raise SystemExit(f"Missing required environment variables: {', '.join(missing)}")
    print(f"Seeded '{PINECONE_INDEX_NAME}' with {seed_index()} projects.")


if __name__ == "__main__":
    main()
