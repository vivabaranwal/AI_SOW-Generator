"""LangGraph nodes for the SOW generation pipeline.

The graph runs three nodes in sequence:

    retrieve_context  ->  extract_sow  ->  validate_sow

Node 3 is a fact-checking agent: it re-reads the generated SOW against the
original transcript *and* the retrieved past-project context, and reports any
claim that is not grounded in either source. Its verdict is what stops a
hallucinated SOW from being posted into a Google Chat thread.
"""

import json
import logging

from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL
from app.core.schema import SOWExtraction, ValidationReport
from app.core.state import GraphState
from app.services.retrieval_service import retrieve_relevant_projects

logger = logging.getLogger(__name__)


def _build_llm(temperature: float) -> ChatGoogleGenerativeAI:
    """Construct the Gemini client used by the extraction and validation nodes."""
    return ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
        temperature=temperature,
        google_api_key=GEMINI_API_KEY,
    )


# ── Node 1: Retrieve Context ──────────────────────────────────────────────────

def retrieve_context(state: GraphState) -> dict:
    logger.info("NODE 1: retrieve_context")
    raw_transcript = state["raw_transcript"]

    # Delegate similarity search and vector DB lookups to the retrieval service.
    formatted_context_string = retrieve_relevant_projects(raw_transcript)

    if not formatted_context_string:
        logger.warning("No past projects retrieved; SOW will rely on the transcript alone.")

    return {"retrieved_context": formatted_context_string}


# ── Node 2: Extract SOW ───────────────────────────────────────────────────────

EXTRACTION_PROMPT = """\
You are a Senior Technical Solutions Architect at Brainvire.
Extract the project requirements from the client transcript and format them for a
formal Statement of Work (SOW).

RULES:
1. Write in a highly professional, contractual tone.
2. Be exhaustive. Generate detailed assumptions, dependencies, and risks based on
   the technical context.
3. Explicitly define what is OUT OF SCOPE to protect the agency from scope creep.
4. Strictly use the Past Brainvire Projects to determine the correct tech stack and
   team structure.
5. Ground every claim in the transcript or the past projects below. Do not invent
   integrations, team roles, or technologies that appear in neither source.

PAST BRAINVIRE PROJECTS:
{retrieved_context}

CLIENT TRANSCRIPT:
{raw_transcript}
"""


def extract_sow(state: GraphState) -> dict:
    logger.info("NODE 2: extract_sow")

    llm = _build_llm(temperature=0.2)

    # Bind the Pydantic schema so Gemini returns validated structured output.
    structured_llm = llm.with_structured_output(SOWExtraction)

    prompt = EXTRACTION_PROMPT.format(
        retrieved_context=state.get("retrieved_context") or "(none available)",
        raw_transcript=state["raw_transcript"],
    )

    result = structured_llm.invoke(prompt)
    return {"extracted_json": result.model_dump()}


# ── Node 3: Validate SOW (fact-checking agent) ────────────────────────────────

VALIDATION_PROMPT = """\
You are a meticulous SOW Quality Auditor. Fact-check a generated Statement of Work
against its two permitted sources of truth: the original client transcript and the
retrieved past Brainvire projects.

Audit against these four criteria:

(A) IDENTITY — Do project_name, domain, and project_background accurately reflect
    what was actually discussed in the transcript? Flag any invention.

(B) SCOPE — Are the phases and deliverables directly grounded in the transcript?
    Flag anything fabricated or never mentioned.

(C) ASSUMPTIONS — Are the assumptions and risks genuinely specific to this project,
    or generic boilerplate that could apply to any project?

(D) HALLUCINATION — Are there technical claims, integrations, team roles, or
    dependencies in the SOW with NO basis in either source below?

Important: a tech-stack or team-role entry drawn from the PAST BRAINVIRE PROJECTS is
legitimately grounded even if the transcript never named it, because the SOW is
required to reuse Brainvire's proven stacks. Do not flag those as hallucinations.

Mark an issue CRITICAL only for genuine hallucinations or fundamental mismatches.
Use MINOR for boilerplate or small imprecision. Return an empty issue list if the
SOW is fully grounded.

ORIGINAL CLIENT TRANSCRIPT:
{raw_transcript}

RETRIEVED PAST BRAINVIRE PROJECTS:
{retrieved_context}

GENERATED SOW (JSON):
{sow_summary}
"""


def validate_sow(state: GraphState) -> dict:
    logger.info("NODE 3: validate_sow")

    extracted_json = state.get("extracted_json") or {}
    if not extracted_json:
        return {
            "validation_passed": False,
            "validation_notes": "No SOW was produced by the extraction node, so there was nothing to validate.",
            "validation_issues": [],
            "validation_skipped": False,
        }

    prompt = VALIDATION_PROMPT.format(
        raw_transcript=state["raw_transcript"],
        retrieved_context=state.get("retrieved_context") or "(none available)",
        sow_summary=json.dumps(extracted_json, indent=2),
    )

    # Reuse the structured-output path rather than parsing JSON out of prose:
    # the previous hand-rolled parser silently failed on every run.
    llm = _build_llm(temperature=0.1)
    structured_llm = llm.with_structured_output(ValidationReport)

    try:
        report: ValidationReport = structured_llm.invoke(prompt)
    except Exception as exc:  # noqa: BLE001 - validator must not crash the pipeline
        logger.exception("Validator failed to produce a report")
        return {
            "validation_passed": False,
            "validation_notes": (
                f"The validator could not complete its review ({exc}). "
                "This SOW has NOT been fact-checked — review it manually before sending to a client."
            ),
            "validation_issues": [],
            "validation_skipped": True,
        }

    issues = [issue.model_dump() for issue in report.issues]
    critical = [i for i in issues if i["severity"] == "CRITICAL"]

    # The verdict is derived in code, not delegated to the model, so the
    # pass/fail rule is deterministic and auditable.
    passed = not critical

    if issues:
        lines = "\n".join(
            f"  • [{i['severity']}/{i['criterion']}] {i['field']}: {i['detail']}"
            for i in issues
        )
        notes = f"{report.summary}\n\nIssues found ({len(issues)}):\n{lines}"
    else:
        notes = report.summary

    logger.info(
        "Validation %s (%d issue(s), %d critical)",
        "PASSED" if passed else "FAILED",
        len(issues),
        len(critical),
    )

    return {
        "validation_passed": passed,
        "validation_notes": notes,
        "validation_issues": issues,
        "validation_skipped": False,
    }
