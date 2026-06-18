from langchain_google_genai import ChatGoogleGenerativeAI
from app.core.state import GraphState
from app.core.schema import SOWExtraction
from app.core.config import GEMINI_API_KEY
from app.services.retrieval_service import retrieve_relevant_projects

def retrieve_context(state: GraphState):
    print("---NODE 1: RETRIEVE CONTEXT---")
    raw_transcript = state["raw_transcript"]
    
    # Delegate similarity search and vector DB lookups to the retrieval service
    formatted_context_string = retrieve_relevant_projects(raw_transcript)
    
    # Return the data to update the LangGraph state
    return {"retrieved_context": formatted_context_string}

def extract_sow(state: GraphState):
    print("---NODE 2 & 3: EXTRACT AND FORMAT SOW---")
    raw_transcript = state["raw_transcript"]
    retrieved_context = state["retrieved_context"]
    
    # 1. Initialize the Gemini LLM
    llm = ChatGoogleGenerativeAI(
        model="models/gemini-2.5-flash",
        temperature=0.2,
        google_api_key=GEMINI_API_KEY
    )
    
    # 2. Bind the Pydantic schema to force JSON output
    structured_llm = llm.with_structured_output(SOWExtraction)
    
    # 3. Create the strict instruction prompt
    prompt = f"""
    You are a Senior Technical Solutions Architect at Brainvire. 
    Extract the project requirements from the client transcript and format them for a formal Statement of Work (SOW).
    
    RULES:
    1. Write in a highly professional, contractual tone.
    2. Be exhaustive. Generate detailed assumptions, dependencies, and risks based on the technical context.
    3. Explicitly define what is OUT OF SCOPE to protect the agency from scope creep.
    4. Strictly use the Past Brainvire Projects to determine the correct tech stack and team structure.
    
    PAST BRAINVIRE PROJECTS:
    {retrieved_context}
    
    CLIENT TRANSCRIPT:
    {raw_transcript}
    """
    
    # 4. Invoke the LLM and convert the output
    result = structured_llm.invoke(prompt)
    
    # 5. Return the extracted data to the state
    return {"extracted_json": result.model_dump()}

