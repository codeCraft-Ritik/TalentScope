"""FastAPI request and response schemas."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.posting import ClarificationQuestion, JobPosting, SearchPlan
from app.schemas.report import MarketBrief


class AnalysisStartRequest(BaseModel):
    """Accepts either structured fields, a natural-language prompt, or both."""

    natural_language_request: str = Field(
        default="",
        description="Free-form hiring request, e.g. 'Find Senior Data Analyst jobs in Bangalore'",
    )
    role: str = Field(default="", description="Target job title or role")
    location: str = Field(default="", description="City, state, region, or country")
    seniority: str = Field(default="", description="e.g. Junior, Mid, Senior, Lead")
    experience: str = Field(default="", description="e.g. 3-5 years")
    employment_type: str = Field(default="", description="e.g. Full-time, Contract")
    work_mode: str = Field(default="", description="Remote, Hybrid, On-site, or Any")
    currency: str = Field(default="", description="Preferred reporting currency, e.g. USD, INR, GBP, EUR")
    additional_requirements: str = Field(default="", description="Extra domain or skill context")
    user_id: str = Field(default="default-user", description="Used for LangGraph Store preferences")


class ClarificationSubmitRequest(BaseModel):
    answers: dict[str, str] = Field(
        ...,
        description="Mapping from question ID (or question text) to the user's answer",
    )


class SearchPlanApprovalRequest(BaseModel):
    approved: bool = True
    title_variants: list[str] | None = None
    location: str | None = None
    country_code: str | None = None
    date_range_days: int | None = Field(default=None, ge=1, le=90)
    target_postings: int | None = Field(default=None, ge=10, le=500)
    keywords: list[str] | None = None
    remote_only: bool | None = None


class PreferencesUpdateRequest(BaseModel):
    preferred_currency: str | None = None
    preferred_country: str | None = None
    preferred_date_range_days: int | None = Field(default=None, ge=1, le=90)
    preferred_target_postings: int | None = Field(default=None, ge=10, le=500)


class ExecutionEvent(BaseModel):
    timestamp: str
    node: str
    stage: str
    message: str
    level: Literal["info", "warning", "error"] = "info"


class AnalysisStatusResponse(BaseModel):
    thread_id: str
    status: Literal[
        "running",
        "awaiting_clarification",
        "awaiting_plan_approval",
        "completed",
        "failed",
    ]
    current_stage: str
    role: str = ""
    location: str = ""
    clarification_questions: list[ClarificationQuestion] = Field(default_factory=list)
    search_plan: SearchPlan | None = None
    execution_logs: list[ExecutionEvent] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    postings_count: int = 0
    search_attempt: int = 0
    has_report: bool = False


class PostingsPageResponse(BaseModel):
    thread_id: str
    total: int
    page: int
    page_size: int
    items: list[JobPosting]


class HistoryItem(BaseModel):
    thread_id: str
    role: str
    location: str
    status: str
    created_at: str
    postings_analysed: int = 0
    hiring_outlook: str | None = None
    summary: str | None = None


class HealthResponse(BaseModel):
    status: str
    llm_provider: str
    llm_model: str
    llm_configured: bool
    jobs_provider: str
    serpapi_configured: bool
    adzuna_configured: bool
    public_fallback_enabled: bool
    total_analyses_completed: int
    total_jobs_analysed: int


class ReportResponse(BaseModel):
    thread_id: str
    brief: MarketBrief
    markdown: str
