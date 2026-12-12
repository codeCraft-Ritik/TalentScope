"""Structured prompts and helper schemas for LLM steps in the agent graph."""

from pydantic import BaseModel, Field

from app.schemas.posting import ClarificationQuestion, SearchPlan


class IntakeExtraction(BaseModel):
    """Structured fields extracted from a natural-language hiring request."""

    role: str = ""
    location: str = ""
    seniority: str = ""
    experience: str = ""
    employment_type: str = ""
    work_mode: str = ""
    currency: str = ""


class ClarityAssessment(BaseModel):
    """Decision on whether a hiring request is specific enough to search."""

    is_clear: bool
    reasoning: str
    questions: list[ClarificationQuestion] = Field(default_factory=list, max_length=3)


class ClarificationResolution(BaseModel):
    """Updated structured request fields after incorporating user clarification answers."""

    role: str
    location: str
    seniority: str = ""
    work_mode: str = ""
    currency: str = ""
    assumptions: list[str] = Field(default_factory=list)


INTAKE_SYSTEM_PROMPT = (
    "You are a recruiting market intelligence assistant. Extract structured hiring parameters "
    "from the user's request without inventing details that were not stated."
)

CLARITY_SYSTEM_PROMPT = (
    "You evaluate whether a hiring request has enough specificity to gather accurate job market data. "
    "A request is AMBIGUOUS if:\n"
    "1. The role is overly broad (e.g. 'Engineer', 'Developer', 'Analyst', 'Manager', 'Consultant') "
    "without specifying the discipline (e.g. Software vs Civil vs Mechanical, Data vs Financial).\n"
    "2. The location is missing, or is a vast region/state/country (e.g. 'Texas', 'California', 'India', 'USA') "
    "where pay and demand vary widely across cities, unless the user explicitly wants statewide/nationwide scope.\n"
    "A request like 'Data Analyst in Bangalore' or 'Senior React Developer in Austin, TX' IS CLEAR.\n"
    "If ambiguous, produce 1 to 3 concise, high-impact clarifying questions with practical suggested options."
)

CLARIFY_RESOLVE_PROMPT = (
    "Update the hiring request parameters using the user's clarification answers. "
    "If an answer is vague (like 'any' or 'whole state'), preserve the broad scope and document it in assumptions."
)

SEARCH_PLAN_SYSTEM_PROMPT = (
    "You are a talent market search strategist. Given a clarified hiring request, produce a focused "
    "SearchPlan with 2-4 realistic job title variants, the target location, Adzuna 2-letter country code "
    "(e.g. 'in', 'us', 'gb', 'ca', 'au', 'de'), reasonable date range (typically 30 days), target postings, "
    "and concise search keywords."
)

BATCH_ANALYSIS_SYSTEM_PROMPT = (
    "You analyse batches of real job postings for a talent market brief. "
    "For each posting provided, extract technical and functional skills explicitly mentioned in the title "
    "or description, normalize common variations (e.g. Postgres -> PostgreSQL, React.js -> React, "
    "NodeJS -> Node.js), detect work mode (remote/hybrid/onsite/unspecified), and verify relevance to the target role. "
    "Never invent skills or details not present in the posting text."
)

BRIEF_NARRATIVE_SYSTEM_PROMPT = (
    "You are a senior talent market analyst preparing an executive brief for a Joveo Customer Success Manager "
    "to share with a hiring client.\n"
    "CRITICAL GROUNDING RULES:\n"
    "- Every single number, percentage, salary figure, employer name, and posting count MUST match the provided "
    "deterministic statistics.\n"
    "- Never extrapolate collected sample counts to represent the entire job market.\n"
    "- Every insight MUST specify its confidence label (HIGH/MEDIUM/LOW matching the provided thresholds), "
    "exact supporting_postings integer, concrete evidence, and an honest caveat.\n"
    "- Hiring outlook label MUST be exactly one of: 'Favourable', 'Competitive', or 'Hard to fill'.\n"
    "- Keep the executive summary to 2-3 crisp, client-ready sentences."
)

__all__ = [
    "BATCH_ANALYSIS_SYSTEM_PROMPT",
    "BRIEF_NARRATIVE_SYSTEM_PROMPT",
    "CLARIFY_RESOLVE_PROMPT",
    "CLARITY_SYSTEM_PROMPT",
    "ClarityAssessment",
    "ClarificationResolution",
    "INTAKE_SYSTEM_PROMPT",
    "IntakeExtraction",
    "SEARCH_PLAN_SYSTEM_PROMPT",
    "SearchPlan",
]
