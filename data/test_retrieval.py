import os
from dotenv import load_dotenv
from pinecone import Pinecone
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
index = pc.Index(index_name)

query = "We need a Shopify B2C/B2B dealer portal integrated with NetSuite ERP."
query_vector = embeddings.embed_query(query)

results = index.query(vector=query_vector, top_k=1, include_metadata=True)

if results and results.get("matches"):
    match = results["matches"][0]
    print(f"Match Score: {match['score']:.4f} (Closer to 1.0 is better)")
    print(f"Matched Project: {match['metadata']['project_name']}")
    print(f"Retrieved Context: {match['metadata']['text']}")
else:
    print("No matches found. Database might be empty.")

