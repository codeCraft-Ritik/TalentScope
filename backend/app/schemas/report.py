"""Pydantic schemas for market metrics and the final structured Market Brief."""

from typing import Any, Literal

from pydantic import BaseModel, Field

ConfidenceTag = Literal["HIGH", "MEDIUM", "LOW"]
HiringOutlookLabel = Literal["Favourable", "Competitive", "Hard to fill"]


class EmployerCount(BaseModel):
    employer: str
    posting_count: int
    share_pct: float


class RecencyBucket(BaseModel):
    label: str
    count: int
    share_pct: float


class DateTrendPoint(BaseModel):
    date: str
    count: int


class DemandMetrics(BaseModel):
    total_fetched: int = 0
    duplicates_removed: int = 0
    total_relevant: int = 0
    unique_employers: int = 0
    top_employers: list[EmployerCount] = Field(default_factory=list)
    top_3_concentration_pct: float = 0.0
    recency_buckets: list[RecencyBucket] = Field(default_factory=list)
    daily_trend: list[DateTrendPoint] = Field(default_factory=list)
    work_mode_breakdown: dict[str, int] = Field(default_factory=dict)
    sample_note: str = (
        "Counts reflect deduplicated relevant postings collected in this search sample, "
        "not the entire job market."
    )


class SalaryMetrics(BaseModel):
    target_currency: str = "USD"
    period: Literal["annual"] = "annual"
    disclosed_count: int = 0
    disclosure_rate_pct: float = 0.0
    predicted_excluded_count: int = 0
    min_salary: float | None = None
    max_salary: float | None = None
    median_salary: float | None = None
    p25_salary: float | None = None
    p75_salary: float | None = None
    middle_50_range: tuple[float, float] | None = None
    distribution_buckets: list[dict[str, Any]] = Field(default_factory=list)
    conversion_assumptions: list[str] = Field(default_factory=list)
    has_sufficient_data: bool = False


class SkillStat(BaseModel):
    skill: str
    category: str = "General"
    posting_count: int
    percentage: float


class MarketInsight(BaseModel):
    """Single evidence-backed finding in the market brief."""

    finding: str = Field(..., description="Specific, concrete insight supported by collected postings")
    confidence: ConfidenceTag
    supporting_postings: int = Field(..., ge=0)
    evidence: str = Field(..., description="Concrete figures or employer/posting proof behind the finding")
    caveat: str = Field(default="", description="Limitation or nuance the CSM should share with the client")


class MarketRecommendation(BaseModel):
    """Actionable recruiting guidance for the client campaign."""

    suggested_job_title: str
    recommended_salary_band: str
    top_skills_to_highlight: list[str] = Field(..., min_length=1, max_length=10)
    reasoning: str


class HiringOutlook(BaseModel):
    """Overall market difficulty assessment with exact allowed label."""

    label: HiringOutlookLabel
    one_line_reason: str


class RunNotes(BaseModel):
    """Audit trail of how the brief was produced."""

    original_request: str
    clarification_questions: list[str] = Field(default_factory=list)
    clarification_answers: dict[str, str] = Field(default_factory=dict)
    search_plan: dict[str, Any] = Field(default_factory=dict)
    search_modifications: list[str] = Field(default_factory=list)
    postings_fetched: int = 0
    duplicates_removed: int = 0
    relevant_postings_analysed: int = 0
    search_attempts: int = 1
    data_sources: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    data_limitations: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class LLMBriefNarrative(BaseModel):
    """Schema passed to LLM structured output so narrative is grounded in computed stats."""

    summary: str = Field(..., description="2-3 sentences summarizing the market for the requested role and location")
    insights: list[MarketInsight] = Field(..., min_length=2, max_length=7)
    recommendations: MarketRecommendation
    hiring_outlook: HiringOutlook


class MarketBrief(BaseModel):
    """Complete structured Market Brief output (serialized to JSON and rendered to Markdown)."""

    thread_id: str
    generated_at: str
    role: str
    location: str
    summary: str
    insights: list[MarketInsight]
    recommendations: MarketRecommendation
    hiring_outlook: HiringOutlook
    demand_metrics: DemandMetrics
    salary_metrics: SalaryMetrics
    top_skills: list[SkillStat]
    run_notes: RunNotes
    confidence_thresholds: dict[str, Any] = Field(default_factory=dict)
