import os
import json
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from langchain_google_genai import GoogleGenerativeAIEmbeddings

# Resolve paths relative to this script directory
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(dotenv_path=os.path.join(SCRIPT_DIR, "../.env"))

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

pc = Pinecone(api_key=PINECONE_API_KEY)
embeddings = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001", 
    google_api_key=GEMINI_API_KEY,
    output_dimensionality=768
)

index_name = "brainvire-past-projects"

if index_name not in pc.list_indexes().names():
    pc.create_index(
        name=index_name,
        dimension=768, 
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region="us-east-1")
    )

index = pc.Index(index_name)

dummy_projects_path = os.path.join(SCRIPT_DIR, "seed_data/dummy_projects.json")
with open(dummy_projects_path, "r") as f:
    projects = json.load(f)

vectors_to_upsert = []
for idx, proj in enumerate(projects):
    combined_text = f"Project: {proj['project_name']}. Domain: {proj['domain']}. Tech Stack: {', '.join(proj['tech_stack'])}. Features: {', '.join(proj['core_features'])}."
    vector = embeddings.embed_query(combined_text)
    vectors_to_upsert.append({
        "id": f"proj_{idx}",
        "values": vector,
        "metadata": {"text": combined_text, "project_name": proj['project_name']}
    })

index.upsert(vectors=vectors_to_upsert)
print("Successfully seeded Pinecone database!")