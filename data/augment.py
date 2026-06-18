import os
import json
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

# Resolve paths relative to this script directory
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(dotenv_path=os.path.join(SCRIPT_DIR, "../.env"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY or "your_actual" in GEMINI_API_KEY:
    raise ValueError("Please add your actual Gemini API Key to the .env file first.")

# Define the exact structure we want Gemini to output
class ProjectProfile(BaseModel):
    project_name: str
    domain: str
    tech_stack: list[str]
    core_features: list[str]

class SOWCollection(BaseModel):
    projects: list[ProjectProfile]

# Initialize Gemini 
llm = ChatGoogleGenerativeAI(model="models/gemini-2.5-flash", temperature=0.7, google_api_key=GEMINI_API_KEY)
structured_llm = llm.with_structured_output(SOWCollection)

print("Prompting Gemini to generate 9 synthetic SOW profiles...")

prompt = """
You are a Technical Solutions Architect. Generate exactly 9 diverse software project SOW profiles. 
Vary the domains (e.g., Logistics, Healthcare, Finance) and the tech stacks.
Include modern stacks such as:
- ASP.NET Core Web API with SignalR and Entity Framework
- FastAPI with AI/RAG implementations
- React, Tailwind CSS, and Flutter for mobile/frontend
Keep features concise and realistic.
"""

# Generate the data
result = structured_llm.invoke(prompt)

# Load existing data
file_path = os.path.join(SCRIPT_DIR, "seed_data/dummy_projects.json")
with open(file_path, "r") as f:
    existing_data = json.load(f)

# Append new data
for proj in result.projects:
    existing_data.append(proj.model_dump())

# Save back to JSON
with open(file_path, "w") as f:
    json.dump(existing_data, f, indent=2)

print(f"Successfully generated and added 9 new projects to {file_path}!")

