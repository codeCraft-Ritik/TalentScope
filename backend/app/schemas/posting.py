"""Pydantic models for normalized job postings, search plans, and batch extraction."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ClarificationQuestion(BaseModel):
    """A single targeted clarifying question presented to the user during HITL pause."""

    id: str = Field(..., description="Stable identifier for matching the user's answer")
    question: str = Field(..., description="Clear, concise question for the hiring manager or CSM")
    reason: str = Field(..., description="Why this clarification impacts search scope or accuracy")
    suggested_options: list[str] = Field(
        default_factory=list,
        description="Optional quick-pick choices to speed up clarification",
    )


class SearchPlan(BaseModel):
    """Editable search plan generated before hitting the jobs API."""

    title_variants: list[str] = Field(..., min_length=1, max_length=6)
    location: str = Field(..., description="Normalized city, state, or region")
    country_code: str = Field(
        default="us",
        description="ISO 3166-1 alpha-2 country code supported by Adzuna (e.g. us, in, gb, ca, au)",
    )
    date_range_days: int = Field(default=30, ge=1, le=90)
    target_postings: int = Field(default=100, ge=10, le=500)
    keywords: list[str] = Field(default_factory=list)
    remote_only: bool = False
    rationale: str = Field(default="", description="Brief explanation of why these parameters fit the request")


class JobPosting(BaseModel):
    """Normalized representation of a job posting from Adzuna or fallback public APIs."""

    job_id: str
    title: str
    normalized_title: str = ""
    employer: str = "Undisclosed Employer"
    location: str = ""
    country: str = ""
    description: str = ""
    url: str = ""
    posted_at: datetime | None = None
    posted_days_ago: int | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str = ""
    salary_period: Literal["annual", "monthly", "daily", "hourly", "unknown"] = "unknown"
    salary_is_predicted: bool = False
    employment_type: str = ""
    work_mode: Literal["remote", "hybrid", "onsite", "unspecified"] = "unspecified"
    source: str = "adzuna"
    raw_category: str = ""
    relevance_score: float = 1.0


class PostingSkillExtraction(BaseModel):
    """Skills and seniority extracted from one job posting inside a batch."""

    job_id: str
    extracted_skills: list[str] = Field(default_factory=list)
    detected_work_mode: Literal["remote", "hybrid", "onsite", "unspecified"] = "unspecified"
    is_relevant: bool = True
    relevance_note: str = ""


class BatchAnalysisOutput(BaseModel):
    """Structured LLM output for a single batch of job postings."""

    batch_index: int = 0
    postings: list[PostingSkillExtraction] = Field(default_factory=list)
    batch_themes: list[str] = Field(default_factory=list)
