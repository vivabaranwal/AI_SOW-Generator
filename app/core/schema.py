from pydantic import BaseModel, Field
from typing import List

class ImplementationPhase(BaseModel):
    phase_name: str
    description: str
    estimated_duration: str

class SOWExtraction(BaseModel):
    project_name: str
    domain: str
    project_background: str = Field(description="A detailed paragraph explaining the client's current ecosystem, pain points, and the proposed opportunity.")
    phases: List[ImplementationPhase] = Field(description="Break down the project into distinct implementation phases (e.g., Phase 1 - B2C, Phase 2 - B2B).")
    deliverables: List[str] = Field(description="List of tangible deliverables (e.g., UX/UI Design Specifications, Integration Documentation).")
    assumptions: List[str] = Field(description="Technical and business assumptions required for the project to succeed.")
    tech_stack: List[str] = Field(description="Core platforms, integrations, and languages.")
    team_structure: List[str] = Field(description="Required team roles (e.g., Project Manager, UI Designer, Backend Developer).")
    dependencies: List[str] = Field(description="Things the client must provide to avoid delays (e.g., API keys, NetSuite sandbox access).")
    risks: List[str] = Field(description="Potential project risks and mitigation strategies.")
    out_of_scope: List[str] = Field(description="Specific items, features, or integrations that are explicitly NOT included in this SOW.")