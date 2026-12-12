"""Typed state schemas for the Talent Market Scout LangGraph workflow."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class MarketScoutState(TypedDict, total=False):
    """Primary state passed across nodes in the Market Scout StateGraph."""

    # Session & user context
    thread_id: str
    user_id: str
    created_at: str
    auto_approve_plan: bool

    # Intake fields
    original_request: str
    role: str
    location: str
    seniority: str
    employment_type: str
    work_mode: str
    currency: str
    experience: str
    additional_requirements: str

    # Step 2: Clarification HITL
    request_is_clear: bool
    clarity_reasoning: str
    clarification_questions: list[dict[str, Any]]
    clarification_answers: dict[str, str]

    # Step 3: Search planning & approval HITL
    search_plan: dict[str, Any]
    search_plan_approved: bool
    search_modifications: list[str]
    search_attempt: int
    maximum_retries: int
    search_queries: list[str]

    # Collected & deduplicated postings
    raw_job_postings: list[dict[str, Any]]
    deduplicated_postings: list[dict[str, Any]]
    relevant_postings: list[dict[str, Any]]
    total_postings: int
    total_fetched_count: int
    duplicates_removed_count: int
    data_sources_used: list[str]
    volume_sufficient: bool

    # Step 4: Parallel batch analysis (merged via operator.add)
    batch_analysis_results: Annotated[list[dict[str, Any]], operator.add]
    merged_batch_summary: dict[str, Any]

    # Step 5: Computed market intelligence
    market_statistics: dict[str, Any]
    salary_statistics: dict[str, Any]
    skill_statistics: list[dict[str, Any]]
    confidence_scores: dict[str, Any]
    hiring_outlook: dict[str, str]
    draft_narrative: dict[str, Any]
    final_market_brief: dict[str, Any]
    final_markdown: str

    # Observability & errors
    current_stage: str
    fatal_error: bool
    execution_logs: Annotated[list[dict[str, Any]], operator.add]
    errors: Annotated[list[str], operator.add]
    warnings: Annotated[list[str], operator.add]


class BatchWorkerState(TypedDict):
    """Isolated payload sent to parallel `analyse_postings` workers via Send()."""

    batch_index: int
    role: str
    location: str
    postings: list[dict[str, Any]]
