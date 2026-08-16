from pydantic import BaseModel, Field
from typing import List, Literal

class ImplementationPhase(BaseModel):
    phase_name: str
    description: str
    estimated_duration: str

class ValidationIssue(BaseModel):
    """A single fact-checking finding raised against the generated SOW."""
    criterion: Literal["IDENTITY", "SCOPE", "ASSUMPTIONS", "HALLUCINATION"] = Field(
        description="Which of the four audit criteria this issue falls under."
    )
    severity: Literal["CRITICAL", "MINOR"] = Field(
        description=(
            "CRITICAL if the SOW states something with no basis in the transcript or "
            "the retrieved projects (a hallucination or a fundamental mismatch). "
            "MINOR for generic boilerplate or small imprecision."
        )
    )
    field: str = Field(description="The SOW field the issue applies to, e.g. 'tech_stack'.")
    detail: str = Field(description="One sentence describing exactly what is wrong.")


class ValidationReport(BaseModel):
    """Structured output of the fact-checking validator node."""
    issues: List[ValidationIssue] = Field(
        default_factory=list,
        description="Every issue found. Use an empty list if the SOW is fully grounded.",
    )
    summary: str = Field(description="One sentence overall verdict.")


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