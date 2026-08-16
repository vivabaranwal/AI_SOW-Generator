"""Generate additional synthetic past-project profiles for the RAG corpus.

Appends to data/seed_data/dummy_projects.json. Re-run data.seed afterwards to
push the new profiles into Pinecone.

    python -m data.augment
"""

import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL

PROFILE_COUNT = 9


class ProjectProfile(BaseModel):
    project_name: str
    domain: str
    tech_stack: list[str]
    core_features: list[str]


class SOWCollection(BaseModel):
    projects: list[ProjectProfile]


PROMPT = f"""
You are a Technical Solutions Architect. Generate exactly {PROFILE_COUNT} diverse
software project SOW profiles. Vary the domains (e.g. Logistics, Healthcare,
Finance) and the tech stacks. Include modern stacks such as:
- ASP.NET Core Web API with SignalR and Entity Framework
- FastAPI with AI/RAG implementations
- React, Tailwind CSS, and Flutter for mobile/frontend
Keep features concise and realistic.
"""


def main() -> None:
    if not GEMINI_API_KEY:
        raise SystemExit("GEMINI_API_KEY is not set. Add it to your .env file first.")

    llm = ChatGoogleGenerativeAI(
        model=GEMINI_MODEL, temperature=0.7, google_api_key=GEMINI_API_KEY
    )
    structured_llm = llm.with_structured_output(SOWCollection)

    print(f"Prompting {GEMINI_MODEL} for {PROFILE_COUNT} synthetic SOW profiles...")
    result = structured_llm.invoke(PROMPT)

    file_path = os.path.join(SCRIPT_DIR, "seed_data", "dummy_projects.json")
    with open(file_path, "r", encoding="utf-8") as fh:
        existing_data = json.load(fh)

    # Skip duplicates so repeated runs do not bloat the corpus.
    known_names = {p.get("project_name") for p in existing_data}
    added = 0
    for proj in result.projects:
        if proj.project_name in known_names:
            continue
        existing_data.append(proj.model_dump())
        known_names.add(proj.project_name)
        added += 1

    with open(file_path, "w", encoding="utf-8") as fh:
        json.dump(existing_data, fh, indent=2)

    print(f"Added {added} new projects ({len(existing_data)} total) to {file_path}")
    print("Run `python -m data.seed` to push them into Pinecone.")


if __name__ == "__main__":
    main()
