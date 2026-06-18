from typing import TypedDict, Optional

class GraphState(TypedDict):
    raw_transcript: str
    retrieved_context: Optional[str]
    extracted_json: Optional[dict]
    error: Optional[str]
