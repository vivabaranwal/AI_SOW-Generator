from typing import TypedDict, Optional, List


class GraphState(TypedDict):
    raw_transcript: str
    retrieved_context: Optional[str]
    extracted_json: Optional[dict]
    error: Optional[str]

    # Populated by the validator node (Node 3).
    validation_passed: Optional[bool]
    validation_notes: Optional[str]
    validation_issues: Optional[List[dict]]
    # True when the validator itself errored, so a "passed" verdict is not
    # evidence the SOW was actually checked.
    validation_skipped: Optional[bool]
