"""FastAPI REST endpoints for running, resuming, inspecting, and exporting market briefs."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app.agent.checkpointer import get_store, load_user_preferences, save_user_preferences
from app.analysis.markdown import render_market_brief_markdown
from app.config import get_settings
from app.schemas.posting import SearchPlan
from app.schemas.request import (
    AnalysisStartRequest,
    AnalysisStatusResponse,
    ClarificationSubmitRequest,
    HealthResponse,
    HistoryItem,
    PostingsPageResponse,
    PreferencesUpdateRequest,
    ReportResponse,
    SearchPlanApprovalRequest,
)
from app.services.runner import get_runner

router = APIRouter(prefix="/api", tags=["Market Scout"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    runner = get_runner()
    completed, total_jobs = runner.get_aggregate_stats()
    return HealthResponse(
        status="ok",
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        llm_configured=settings.has_llm_credentials(),
        jobs_provider=settings.active_jobs_provider,
        serpapi_configured=settings.has_serpapi_credentials,
        adzuna_configured=settings.has_adzuna_credentials,
        public_fallback_enabled=settings.enable_public_fallback_api,
        total_analyses_completed=completed,
        total_jobs_analysed=total_jobs,
    )


@router.post("/analysis/start", response_model=AnalysisStatusResponse)
def start_analysis(payload: AnalysisStartRequest) -> AnalysisStatusResponse:
    if not payload.natural_language_request.strip() and not payload.role.strip():
        raise HTTPException(
            status_code=422,
            detail="Provide either a natural-language request or a target job role.",
        )
    runner = get_runner()
    return runner.start_analysis(payload, background=False)


@router.get("/analysis/{thread_id}/status", response_model=AnalysisStatusResponse)
def get_analysis_status(thread_id: str) -> AnalysisStatusResponse:
    runner = get_runner()
    try:
        return runner.get_status(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/analysis/{thread_id}/clarify", response_model=AnalysisStatusResponse)
def submit_clarification(thread_id: str, payload: ClarificationSubmitRequest) -> AnalysisStatusResponse:
    runner = get_runner()
    try:
        return runner.submit_clarification(thread_id, payload.answers)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/analysis/{thread_id}/search-plan", response_model=SearchPlan)
def get_search_plan(thread_id: str) -> SearchPlan:
    runner = get_runner()
    try:
        return runner.get_search_plan(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/analysis/{thread_id}/approve-plan", response_model=AnalysisStatusResponse)
def approve_search_plan(
    thread_id: str,
    payload: SearchPlanApprovalRequest,
    sync: bool = Query(default=False, description="Run fetch & analysis synchronously if true"),
) -> AnalysisStatusResponse:
    runner = get_runner()
    updates: dict[str, Any] = payload.model_dump(exclude_none=True)
    try:
        return runner.approve_search_plan(thread_id, updates=updates, background=not sync)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/analysis/{thread_id}/report", response_model=ReportResponse)
def get_report(thread_id: str) -> ReportResponse:
    runner = get_runner()
    try:
        brief, markdown = runner.get_report(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if not markdown:
        markdown = render_market_brief_markdown(brief)
    return ReportResponse(thread_id=thread_id, brief=brief, markdown=markdown)


@router.get("/analysis/{thread_id}/postings", response_model=PostingsPageResponse)
def get_postings(
    thread_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str = Query(default="", description="Filter title, employer, or description"),
    work_mode: str = Query(default="", description="Filter by remote/hybrid/onsite/unspecified"),
    has_salary: bool | None = Query(default=None, description="Filter postings with disclosed salary"),
) -> PostingsPageResponse:
    runner = get_runner()
    try:
        postings = runner.get_postings(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    filtered = postings
    if search.strip():
        q = search.strip().lower()
        filtered = [
            p
            for p in filtered
            if q in p.title.lower() or q in p.employer.lower() or q in p.location.lower() or q in p.description.lower()
        ]
    if work_mode.strip():
        wm = work_mode.strip().lower()
        filtered = [p for p in filtered if p.work_mode.lower() == wm]
    if has_salary is True:
        filtered = [p for p in filtered if (p.salary_min is not None or p.salary_max is not None)]
    elif has_salary is False:
        filtered = [p for p in filtered if p.salary_min is None and p.salary_max is None]

    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size

    return PostingsPageResponse(
        thread_id=thread_id,
        total=total,
        page=page,
        page_size=page_size,
        items=filtered[start:end],
    )


@router.get("/analysis/{thread_id}/export/json")
def export_json(thread_id: str) -> Response:
    runner = get_runner()
    try:
        brief, _ = runner.get_report(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    content = json.dumps(brief.model_dump(mode="json"), indent=2)
    return Response(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="market_brief_{thread_id}.json"'},
    )


@router.get("/analysis/{thread_id}/export/markdown")
def export_markdown(thread_id: str) -> Response:
    runner = get_runner()
    try:
        brief, markdown = runner.get_report(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    md_content = markdown or render_market_brief_markdown(brief)
    return Response(
        content=md_content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="market_brief_{thread_id}.md"'},
    )


@router.get("/history", response_model=list[HistoryItem])
def get_history() -> list[HistoryItem]:
    return get_runner().list_history()


@router.get("/preferences")
def get_preferences(user_id: str = Query(default="default-user")) -> dict[str, Any]:
    return load_user_preferences(get_store(), user_id)


@router.put("/preferences")
def update_preferences(
    payload: PreferencesUpdateRequest,
    user_id: str = Query(default="default-user"),
) -> dict[str, Any]:
    return save_user_preferences(get_store(), user_id, payload.model_dump(exclude_none=True))
