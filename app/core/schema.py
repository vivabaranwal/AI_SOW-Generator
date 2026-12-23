from pydantic import BaseModel, Field
from typing import Annotated, List, Literal, Optional


# ── Validator models ──────────────────────────────────────────────────────────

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


# ── SOW sub-structures ────────────────────────────────────────────────────────
# These mirror the tables in Brainvire's standard SOW format. Each is a real
# table in the delivered document, so the model must produce the columns rather
# than a flat list that would have to be reformatted by hand later.

class DeliveryStage(BaseModel):
    """One row of the Project Approach table (UX/UI Design, Build, QA & Launch)."""
    stage_name: str = Field(description="e.g. 'UX / UI Design', 'Build & Integration', 'QA & Launch'.")
    description: str = Field(
        description=(
            "Two to three sentences describing what happens in this stage for THIS "
            "project, naming the actual platforms and integrations involved."
        )
    )


class ImplementationPhase(BaseModel):
    """A delivery phase, e.g. 'Phase 1 - B2C Experience'."""
    phase_name: str = Field(description="e.g. 'Implementation Phase 1 - Driver Mobile Application'.")
    description: str = Field(
        description=(
            "A full paragraph (4-6 sentences) explaining the business rationale for "
            "this phase, what it delivers, and why it is sequenced here."
        )
    )
    estimated_duration: str = Field(description="e.g. '10 Weeks' or '13 April 2026 - 29 June 2026'.")
    stage_timeline: List[DeliveryStage] = Field(
        default_factory=list,
        description="Optional per-stage breakdown of this phase with durations in the description.",
    )


class WorkstreamDeliverable(BaseModel):
    """One row of the Deliverables table: Workstream | Activities | Deliverables."""
    workstream: str = Field(
        description="e.g. 'Integration Definition & Design Specification Document'."
    )
    activities: List[str] = Field(
        description="4-8 specific activities performed in this workstream for THIS project."
    )
    deliverables: List[str] = Field(
        description="4-8 concrete artifacts produced, naming document types (PDF, source code, etc.)."
    )


class Dependency(BaseModel):
    """One row of the Project Dependencies table."""
    dependency: str = Field(description="What must be provided, specific to this project.")
    responsibility: Literal["Client", "Client / Third Party", "Brainvire", "Shared"] = Field(
        description="Who owns providing it."
    )
    impact_if_delayed: str = Field(description="Concrete consequence, e.g. 'Configuration and testing will be blocked'.")


class Risk(BaseModel):
    """One row of the Project Risks table."""
    risk: str = Field(description="The risk, specific to this project's technology and context.")
    potential_impact: str = Field(description="What happens to cost, timeline, or quality.")
    mitigation_strategy: str = Field(description="Concrete action taken to reduce the risk.")
    owner: str = Field(description="e.g. 'Client / Integration Team', 'Development Team'.")


class TeamRole(BaseModel):
    """One row of the Project Team Structure table."""
    role: str = Field(description="e.g. 'Backend & Integration Developers', 'Technical Lead'.")
    responsibilities: str = Field(
        description="One to two sentences naming this project's actual technologies."
    )


class PhaseScopeExclusion(BaseModel):
    """Out-of-scope items grouped by phase, as in the reference SOW."""
    phase_name: str = Field(description="Which phase these exclusions apply to.")
    exclusions: List[str] = Field(description="8-15 specific exclusions for this phase.")


# ── Main extraction model ─────────────────────────────────────────────────────

class SOWExtraction(BaseModel):
    """The project-specific content of a Brainvire Statement of Work.

    Deliberately excludes contractual boilerplate (payment terms, warranty,
    acceptance, signatures). That language is fixed, carries legal weight, and is
    inserted from app.core.boilerplate rather than generated.
    """

    # Identity
    project_name: str = Field(description="e.g. 'Wet Sounds (Shopify)'.")
    client_name: str = Field(
        description="The client organisation's name as stated in the transcript. "
        "Use 'CLIENT' only if genuinely not stated."
    )
    domain: str = Field(description="e.g. 'eCommerce', 'Logistics', 'Healthcare'.")

    # Scope of Work
    project_background: str = Field(
        description=(
            "THREE full paragraphs, matching a formal SOW's Background & Opportunity "
            "section. Paragraph 1: the client's current fragmented ecosystem and the "
            "specific operational pain points, with figures from the transcript where "
            "given. Paragraph 2: the opportunity Brainvire identified and the business "
            "outcomes it delivers. Paragraph 3: how the phased approach supports the "
            "client's timelines. Write in third person, contractual register."
        )
    )
    project_approach: str = Field(
        description=(
            "Two paragraphs describing the agile delivery methodology and the "
            "cross-functional team, naming this project's actual technologies."
        )
    )
    delivery_stages: List[DeliveryStage] = Field(
        description=(
            "The standard delivery framework as a 3-row table: UX / UI Design, "
            "Build & Integration, QA & Launch. Describe each for THIS project."
        )
    )

    phases: List[ImplementationPhase] = Field(
        description="2-4 implementation phases, each with a full descriptive paragraph."
    )

    workstream_deliverables: List[WorkstreamDeliverable] = Field(
        description=(
            "3-5 workstreams with their activities and deliverables. Typically: "
            "design/specification documentation, core platform development, "
            "integrations, and QA. This is the main Deliverables table."
        )
    )

    # Supporting detail
    assumptions: List[str] = Field(
        description=(
            "20-30 PROJECT-SPECIFIC assumptions. Be exhaustive and concrete: name "
            "actual platforms, APIs, licences, data ownership, and environment access "
            "relevant to this engagement. Each should be a full sentence in "
            "contractual register, typically starting 'It is assumed that...'. Do NOT "
            "include generic legal boilerplate about MSAs, payment, or IP; those are "
            "appended automatically."
        )
    )
    tech_stack: List[str] = Field(
        description="Core platforms and integrations, each with a short role description."
    )
    team_structure: List[TeamRole] = Field(
        description="8-10 roles with responsibilities naming this project's technologies."
    )
    dependencies: List[Dependency] = Field(
        description="8-14 dependencies as a 3-column table."
    )
    risks: List[Risk] = Field(
        description="4-8 risks as a 4-column table with concrete mitigations."
    )
    out_of_scope: List[PhaseScopeExclusion] = Field(
        description=(
            "Exclusions grouped per phase, 8-15 items each. Be aggressive and specific "
            "about protecting against scope creep."
        )
    )

    # Optional schedule metadata
    project_schedule_note: Optional[str] = Field(
        default=None,
        description="One paragraph introducing the schedule and its phasing.",
    )


# ── Export request model ──────────────────────────────────────────────────────
# What POST /api/sow-docx accepts. Same shape as SOWExtraction, but every field is
# optional and bounded, because this comes from a visitor rather than the model.

ShortText = Annotated[str, Field(max_length=500)]
LongText = Annotated[str, Field(max_length=20_000)]
Line = Annotated[str, Field(max_length=4_000)]
Lines = Annotated[List[Line], Field(max_length=100)]


class _StageIn(BaseModel):
    stage_name: ShortText = ""
    description: Line = ""


class _PhaseIn(BaseModel):
    phase_name: ShortText = ""
    description: Line = ""
    estimated_duration: ShortText = ""
    stage_timeline: List[_StageIn] = Field(default=[], max_length=30)


class _WorkstreamIn(BaseModel):
    workstream: ShortText = ""
    activities: Lines = []
    deliverables: Lines = []


class _DependencyIn(BaseModel):
    dependency: Line = ""
    responsibility: ShortText = "Client"
    impact_if_delayed: Line = ""


class _RiskIn(BaseModel):
    risk: Line = ""
    potential_impact: Line = ""
    mitigation_strategy: Line = ""
    owner: ShortText = ""


class _RoleIn(BaseModel):
    role: ShortText = ""
    responsibilities: Line = ""


class _ExclusionsIn(BaseModel):
    phase_name: ShortText = ""
    exclusions: Lines = []


class SOWDocument(BaseModel):
    project_name: ShortText
    client_name: ShortText = "CLIENT"
    domain: ShortText = "N/A"
    project_background: LongText = ""
    project_approach: LongText = ""
    delivery_stages: List[_StageIn] = Field(default=[], max_length=30)
    phases: List[_PhaseIn] = Field(default=[], max_length=30)
    workstream_deliverables: List[_WorkstreamIn] = Field(default=[], max_length=30)
    assumptions: Lines = []
    tech_stack: Lines = []
    team_structure: List[_RoleIn] = Field(default=[], max_length=50)
    dependencies: List[_DependencyIn] = Field(default=[], max_length=50)
    risks: List[_RiskIn] = Field(default=[], max_length=50)
    out_of_scope: List[_ExclusionsIn] = Field(default=[], max_length=30)
    project_schedule_note: Optional[LongText] = None
