"""LangGraph node implementations for the Talent Market Scout Agent."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.store.base import BaseStore
from langgraph.types import interrupt

from app.agent.checkpointer import load_user_preferences, save_user_preferences
from app.agent.prompts import (
    BATCH_ANALYSIS_SYSTEM_PROMPT,
    BRIEF_NARRATIVE_SYSTEM_PROMPT,
    CLARIFY_RESOLVE_PROMPT,
    CLARITY_SYSTEM_PROMPT,
    INTAKE_SYSTEM_PROMPT,
    SEARCH_PLAN_SYSTEM_PROMPT,
    ClarificationResolution,
    ClarityAssessment,
    IntakeExtraction,
)
from app.agent.state import BatchWorkerState, MarketScoutState
from app.analysis.compensation import compute_salary_metrics
from app.analysis.deduplication import deduplicate_job_postings, filter_relevant_postings
from app.analysis.markdown import render_market_brief_markdown
from app.analysis.metrics import (
    assign_confidence_tag,
    build_deterministic_narrative,
    compute_demand_metrics,
    utc_now_iso,
)
from app.analysis.skills import aggregate_skills, extract_deterministic_skills
from app.config import get_settings
from app.schemas.posting import (
    BatchAnalysisOutput,
    ClarificationQuestion,
    JobPosting,
    PostingSkillExtraction,
    SearchPlan,
)
from app.schemas.report import (
    DemandMetrics,
    LLMBriefNarrative,
    MarketBrief,
    RunNotes,
    SalaryMetrics,
    SkillStat,
)
from app.services.llm import get_primary_and_fallback_models, invoke_structured_safe
from app.tools.jobs_api import (
    COUNTRY_DEFAULT_CURRENCY,
    ALL_JOBS_TOOLS,
    infer_country_code,
    search_adzuna_jobs,
    search_remotive_jobs,
)

logger = logging.getLogger(__name__)

# Broad role titles that typically need discipline clarification
AMBIGUOUS_GENERIC_ROLES = {
    "engineer",
    "developer",
    "programmer",
    "analyst",
    "manager",
    "consultant",
    "specialist",
    "associate",
    "coordinator",
    "director",
    "lead",
    "architect",
    "technician",
    "intern",
    "designer",
}

# Broad regions/states/countries where city-level clarification improves market accuracy
AMBIGUOUS_BROAD_LOCATIONS = {
    "texas",
    "tx",
    "california",
    "ca",
    "florida",
    "fl",
    "new york state",
    "india",
    "usa",
    "us",
    "united states",
    "uk",
    "united kingdom",
    "canada",
    "australia",
    "germany",
    "europe",
    "asia",
}

VAGUE_ANSWER_TOKENS = {"", "any", "anything", "whatever", "no preference", "n/a", "na", "unsure", "not sure", "all"}


def _log_event(node: str, stage: str, message: str, level: str = "info") -> dict[str, Any]:
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "node": node,
        "stage": stage,
        "message": message,
        "level": level,
    }


def _heuristic_intake_parse(text: str) -> tuple[str, str]:
    """Extract role and location from common phrasing like 'Find Data Analyst jobs in Bangalore'."""
    cleaned = re.sub(r"^(find|search|look for|get|scout|need|hiring)\s+", "", text.strip(), flags=re.IGNORECASE)
    match = re.search(r"(.+?)\s+(?:jobs?|roles?|positions?)?\s*\bin\b\s+(.+)", cleaned, flags=re.IGNORECASE)
    if match:
        role = re.sub(r"\s+(jobs?|roles?|positions?)$", "", match.group(1).strip(), flags=re.IGNORECASE)
        location = match.group(2).strip(" .,!?")
        return role.strip(), location.strip()
    return cleaned.strip(), ""


def intake_request(state: MarketScoutState, *, store: BaseStore) -> dict[str, Any]:
    """Node 1: Normalize raw user input and merge user preferences from LangGraph Store."""
    settings = get_settings()
    user_id = state.get("user_id") or "default-user"
    prefs = load_user_preferences(store, user_id)

    original_request = (state.get("original_request") or "").strip()
    role = (state.get("role") or "").strip()
    location = (state.get("location") or "").strip()
    seniority = (state.get("seniority") or "").strip()
    work_mode = (state.get("work_mode") or "").strip()
    currency = (state.get("currency") or "").strip()
    employment_type = (state.get("employment_type") or "").strip()
    experience = (state.get("experience") or "").strip()

    warnings: list[str] = []

    if original_request and (not role or not location):
        primary, fallback = get_primary_and_fallback_models(settings)
        extracted, llm_warnings = invoke_structured_safe(
            IntakeExtraction,
            [
                SystemMessage(content=INTAKE_SYSTEM_PROMPT),
                HumanMessage(content=f"Hiring request: {original_request}"),
            ],
            primary_model=primary,
            fallback_model=fallback,
        )
        if extracted:
            role = role or extracted.role.strip()
            location = location or extracted.location.strip()
            seniority = seniority or extracted.seniority.strip()
            experience = experience or extracted.experience.strip()
            employment_type = employment_type or extracted.employment_type.strip()
            work_mode = work_mode or extracted.work_mode.strip()
            currency = currency or extracted.currency.strip()
        else:
            h_role, h_loc = _heuristic_intake_parse(original_request)
            role = role or h_role
            location = location or h_loc
            if llm_warnings and settings.has_llm_credentials():
                warnings.extend(llm_warnings)

    if not original_request:
        parts = [p for p in (seniority, role) if p]
        role_phrase = " ".join(parts) or "Unspecified Role"
        original_request = f"{role_phrase} in {location or 'Unspecified Location'}"

    country_code = infer_country_code(location, prefs.get("preferred_country", settings.adzuna_default_country))
    if not currency:
        if prefs.get("has_saved_preferences") and prefs.get("preferred_currency"):
            currency = str(prefs["preferred_currency"])
        else:
            currency = COUNTRY_DEFAULT_CURRENCY.get(country_code, prefs.get("preferred_currency", settings.default_currency))

    full_role = f"{seniority} {role}".strip() if seniority and seniority.lower() not in role.lower() else role

    return {
        "original_request": original_request,
        "role": full_role or role,
        "location": location,
        "seniority": seniority,
        "employment_type": employment_type,
        "work_mode": work_mode,
        "currency": currency.upper(),
        "experience": experience,
        "search_attempt": 1,
        "maximum_retries": settings.max_search_retries,
        "raw_job_postings": [],
        "search_modifications": [],
        "data_sources_used": [],
        "current_stage": "intake_request",
        "warnings": warnings,
        "execution_logs": [
            _log_event(
                "intake_request",
                "Understanding request",
                f"Parsed request for role='{full_role or role}', location='{location}', currency='{currency.upper()}'.",
            )
        ],
    }


def _deterministic_clarity_check(role: str, location: str) -> tuple[bool, str, list[ClarificationQuestion]]:
    role_norm = re.sub(r"[^a-z0-9\s]", "", (role or "").lower()).strip()
    loc_norm = re.sub(r"[^a-z0-9\s]", "", (location or "").lower()).strip()
    questions: list[ClarificationQuestion] = []
    reasons: list[str] = []

    role_tokens = role_norm.split()
    if not role_norm or role_norm in AMBIGUOUS_GENERIC_ROLES or (
        len(role_tokens) == 2 and role_tokens[0] in {"senior", "junior", "mid", "lead", "staff"} and role_tokens[1] in AMBIGUOUS_GENERIC_ROLES
    ):
        reasons.append(f"Role '{role}' is too broad without specifying functional discipline.")
        questions.append(
            ClarificationQuestion(
                id="role_discipline",
                question=f"Which specific discipline or specialization do you mean for '{role or 'this role'}'?",
                reason="Search queries and salary benchmarks vary widely across engineering/analyst tracks.",
                suggested_options=["Software Engineer", "Data Engineer", "Civil / Mechanical Engineer", "DevOps / Cloud Engineer"],
            )
        )

    if not loc_norm or loc_norm in AMBIGUOUS_BROAD_LOCATIONS:
        reasons.append(f"Location '{location or 'missing'}' covers a wide market with differing pay bands.")
        if "texas" in loc_norm or loc_norm == "tx":
            options = ["Austin, TX", "Dallas, TX", "Houston, TX", "Entire state of Texas"]
        elif "india" in loc_norm:
            options = ["Bangalore", "Hyderabad", "Mumbai / Pune", "Remote across India"]
        else:
            options = ["Specify city (e.g. Austin, TX)", "Remote nationwide", "Entire region/state"]

        questions.append(
            ClarificationQuestion(
                id="location_scope",
                question=f"Should we target a specific city or the entire '{location or 'target'}' region?",
                reason="City-level targeting prevents blending major metro hubs with smaller markets.",
                suggested_options=options,
            )
        )

    # Optional 3rd question when ambiguity is already triggered to improve precision
    if questions:
        questions.append(
            ClarificationQuestion(
                id="seniority_and_mode",
                question="What seniority level and work mode should we prioritize?",
                reason="Seniority shifts compensation bands significantly.",
                suggested_options=["Mid-level (3-5 yrs), Hybrid", "Senior (5+ yrs), Any", "Entry-level, On-site"],
            )
        )

    is_clear = len(questions) == 0
    reasoning = "; ".join(reasons) if reasons else "Role discipline and geographic scope are both specific."
    return is_clear, reasoning, questions[:3]


def assess_request_clarity(state: MarketScoutState) -> dict[str, Any]:
    """Node 2: Determine if request needs HITL clarification (Decision A)."""
    settings = get_settings()
    role = state.get("role", "")
    location = state.get("location", "")

    det_clear, det_reason, det_questions = _deterministic_clarity_check(role, location)
    is_clear = det_clear
    reasoning = det_reason
    questions = det_questions

    # When deterministic check passes, optionally double-check with LLM only if role/location looks weird
    if det_clear and settings.has_llm_credentials():
        primary, fallback = get_primary_and_fallback_models(settings)
        llm_assess, _ = invoke_structured_safe(
            ClarityAssessment,
            [
                SystemMessage(content=CLARITY_SYSTEM_PROMPT),
                HumanMessage(
                    content=(
                        f"Original request: {state.get('original_request', '')}\n"
                        f"Parsed role: {role}\nParsed location: {location}\n"
                        f"Seniority: {state.get('seniority', '')}\nWork mode: {state.get('work_mode', '')}"
                    )
                ),
            ],
            primary_model=primary,
            fallback_model=fallback,
        )
        if llm_assess is not None and not llm_assess.is_clear and llm_assess.questions:
            is_clear = False
            reasoning = llm_assess.reasoning
            questions = llm_assess.questions[:3]
    elif not det_clear and settings.has_llm_credentials():
        primary, fallback = get_primary_and_fallback_models(settings)
        llm_assess, _ = invoke_structured_safe(
            ClarityAssessment,
            [
                SystemMessage(content=CLARITY_SYSTEM_PROMPT),
                HumanMessage(
                    content=(
                        f"Original request: {state.get('original_request', '')}\n"
                        f"Parsed role: {role}\nParsed location: {location}"
                    )
                ),
            ],
            primary_model=primary,
            fallback_model=fallback,
        )
        if llm_assess is not None and not llm_assess.is_clear and llm_assess.questions:
            reasoning = llm_assess.reasoning
            questions = llm_assess.questions[:3]

    return {
        "request_is_clear": is_clear,
        "clarity_reasoning": reasoning,
        "clarification_questions": [q.model_dump() for q in questions],
        "current_stage": "assess_request_clarity",
        "execution_logs": [
            _log_event(
                "assess_request_clarity",
                "Assessing request clarity",
                "Request is clear; proceeding to search plan."
                if is_clear
                else f"Ambiguity detected ({reasoning}). Preparing {len(questions)} clarifying question(s).",
            )
        ],
    }


def clarify_with_user(state: MarketScoutState) -> dict[str, Any]:
    """Node 3 (HITL Pause #1): Pause graph via interrupt() and await user answers."""
    questions = state.get("clarification_questions") or []
    resume_payload = interrupt(
        {
            "type": "clarification",
            "role": state.get("role", ""),
            "location": state.get("location", ""),
            "reasoning": state.get("clarity_reasoning", ""),
            "questions": questions,
        }
    )

    answers: dict[str, str] = {}
    if isinstance(resume_payload, dict):
        raw_answers = resume_payload.get("answers", resume_payload)
        if isinstance(raw_answers, dict):
            answers = {str(k): str(v).strip() for k, v in raw_answers.items()}

    return {
        "clarification_answers": answers,
        "current_stage": "clarify_with_user",
        "execution_logs": [
            _log_event(
                "clarify_with_user",
                "Clarification received",
                f"Resumed execution with {len(answers)} user clarification response(s).",
            )
        ],
    }


def validate_clarification(state: MarketScoutState) -> dict[str, Any]:
    """Node 4: Apply user answers and gracefully guard against vague replies."""
    settings = get_settings()
    answers = state.get("clarification_answers") or {}
    role = state.get("role", "")
    location = state.get("location", "")
    seniority = state.get("seniority", "")
    work_mode = state.get("work_mode", "")
    currency = state.get("currency", "USD")
    warnings: list[str] = []
    modifications: list[str] = list(state.get("search_modifications") or [])

    if settings.has_llm_credentials() and answers:
        primary, fallback = get_primary_and_fallback_models(settings)
        resolved, llm_warnings = invoke_structured_safe(
            ClarificationResolution,
            [
                SystemMessage(content=CLARIFY_RESOLVE_PROMPT),
                HumanMessage(
                    content=json.dumps(
                        {
                            "current_role": role,
                            "current_location": location,
                            "questions": state.get("clarification_questions", []),
                            "answers": answers,
                        }
                    )
                ),
            ],
            primary_model=primary,
            fallback_model=fallback,
        )
        if resolved:
            role = resolved.role.strip() or role
            location = resolved.location.strip() or location
            seniority = resolved.seniority.strip() or seniority
            work_mode = resolved.work_mode.strip() or work_mode
            currency = resolved.currency.strip().upper() or currency
            for assumption in resolved.assumptions:
                modifications.append(assumption)
        else:
            warnings.extend(llm_warnings)
            role, location, seniority, work_mode, extra_mods = _apply_clarification_deterministically(
                role, location, seniority, work_mode, answers
            )
            modifications.extend(extra_mods)
    else:
        role, location, seniority, work_mode, extra_mods = _apply_clarification_deterministically(
            role, location, seniority, work_mode, answers
        )
        modifications.extend(extra_mods)

    # Guard against empty or vague answers so we never loop back into clarification infinitely
    if role.lower() in AMBIGUOUS_GENERIC_ROLES:
        role = f"Software {role}".strip()
        msg = f"Clarification remained broad; defaulted '{state.get('role')}' to '{role}' for focused sampling."
        warnings.append(msg)
        modifications.append(msg)

    if not location:
        location = "United States"
        msg = "No city/region supplied during clarification; defaulted scope to United States."
        warnings.append(msg)
        modifications.append(msg)

    return {
        "role": role,
        "location": location,
        "seniority": seniority,
        "work_mode": work_mode,
        "currency": currency,
        "request_is_clear": True,
        "search_modifications": modifications,
        "warnings": warnings,
        "current_stage": "validate_clarification",
        "execution_logs": [
            _log_event(
                "validate_clarification",
                "Validated clarification",
                f"Updated search target to role='{role}', location='{location}'.",
            )
        ],
    }


def _apply_clarification_deterministically(
    role: str,
    location: str,
    seniority: str,
    work_mode: str,
    answers: dict[str, str],
) -> tuple[str, str, str, str, list[str]]:
    mods: list[str] = []
    for key, val in answers.items():
        val_clean = val.strip()
        val_lower = val_clean.lower()
        k_lower = key.lower()

        if val_lower in VAGUE_ANSWER_TOKENS:
            mods.append(f"Clarification '{key}' answered vaguely ('{val_clean or 'empty'}'); kept broad scope.")
            continue

        if "role" in k_lower or "discipline" in k_lower or "track" in k_lower:
            role = val_clean
            mods.append(f"Refined role to '{role}'.")
        elif "location" in k_lower or "city" in k_lower or "scope" in k_lower:
            if "entire" in val_lower or "whole" in val_lower:
                mods.append(f"Confirmed broad regional scope: '{val_clean}'.")
            else:
                location = val_clean
                mods.append(f"Refined location to '{location}'.")
        elif "seniority" in k_lower or "mode" in k_lower or "level" in k_lower:
            if "remote" in val_lower:
                work_mode = "Remote"
            elif "hybrid" in val_lower:
                work_mode = "Hybrid"
            elif "on-site" in val_lower or "onsite" in val_lower:
                work_mode = "On-site"
            if any(lvl in val_lower for lvl in ("junior", "mid", "senior", "lead", "staff", "entry")):
                seniority = val_clean.split(",")[0].strip()
            mods.append(f"Applied seniority/work-mode clarification: '{val_clean}'.")
        else:
            # Generic key fallback: update role if role was generic, else location if location was broad
            if role.lower() in AMBIGUOUS_GENERIC_ROLES:
                role = val_clean
            elif location.lower() in AMBIGUOUS_BROAD_LOCATIONS:
                location = val_clean

    return role, location, seniority, work_mode, mods


def _build_default_title_variants(role: str) -> list[str]:
    base = role.strip()
    variants = [base]
    lower = base.lower()
    if "data analyst" in lower:
        variants.extend(["Business Data Analyst", "Analytics Specialist"])
    elif "software engineer" in lower:
        variants.extend(["Software Developer", "Backend Engineer", "Full Stack Engineer"])
    elif "frontend" in lower:
        variants.extend(["Frontend Developer", "UI Engineer"])
    elif "backend" in lower:
        variants.extend(["Backend Developer", "Server Engineer"])
    elif "product manager" in lower:
        variants.extend(["Technical Product Manager", "Associate Product Manager"])
    else:
        if "engineer" in lower:
            variants.append(re.sub(r"engineer", "Developer", base, flags=re.IGNORECASE))
        elif "developer" in lower:
            variants.append(re.sub(r"developer", "Engineer", base, flags=re.IGNORECASE))

    # Deduplicate preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for v in variants:
        if v and v.lower() not in seen:
            seen.add(v.lower())
            unique.append(v)
    return unique[:4]


def plan_job_search(state: MarketScoutState, *, store: BaseStore) -> dict[str, Any]:
    """Node 5: Draft an editable SearchPlan (title variants, location, dates, target count)."""
    settings = get_settings()
    prefs = load_user_preferences(store, state.get("user_id") or "default-user")
    role = state.get("role", "Data Analyst")
    location = state.get("location", "Remote")
    country_code = infer_country_code(location, prefs.get("preferred_country", settings.adzuna_default_country))
    date_range = int(prefs.get("preferred_date_range_days", settings.default_date_range_days))
    target_postings = int(prefs.get("preferred_target_postings", settings.default_target_postings))
    remote_only = "remote" in (state.get("work_mode") or "").lower()

    plan = SearchPlan(
        title_variants=_build_default_title_variants(role),
        location=location,
        country_code=country_code,
        date_range_days=date_range,
        target_postings=target_postings,
        keywords=[w for w in role.split() if len(w) > 2][:5],
        remote_only=remote_only,
        rationale=(
            f"Targeting {len(_build_default_title_variants(role))} title variants in '{location}' "
            f"(country={country_code.upper()}) over the past {date_range} days."
        ),
    )

    if settings.has_llm_credentials():
        primary, fallback = get_primary_and_fallback_models(settings)
        llm_plan, _ = invoke_structured_safe(
            SearchPlan,
            [
                SystemMessage(content=SEARCH_PLAN_SYSTEM_PROMPT),
                HumanMessage(
                    content=json.dumps(
                        {
                            "role": role,
                            "location": location,
                            "seniority": state.get("seniority", ""),
                            "work_mode": state.get("work_mode", ""),
                            "additional_requirements": state.get("additional_requirements", ""),
                            "preferred_date_range_days": date_range,
                            "preferred_target_postings": target_postings,
                        }
                    )
                ),
            ],
            primary_model=primary,
            fallback_model=fallback,
        )
        if llm_plan is not None and llm_plan.title_variants:
            # Ensure country code stays valid for Adzuna
            if len(llm_plan.country_code) != 2:
                llm_plan.country_code = country_code
            plan = llm_plan

    return {
        "search_plan": plan.model_dump(),
        "search_queries": plan.title_variants,
        "current_stage": "plan_job_search",
        "execution_logs": [
            _log_event(
                "plan_job_search",
                "Planning search",
                f"Prepared search plan with {len(plan.title_variants)} title variants in {plan.location}.",
            )
        ],
    }


def approve_search_plan(state: MarketScoutState) -> dict[str, Any]:
    """Node 6 (HITL Pause #2): Present SearchPlan for user approval and optional edits."""
    plan_dict = dict(state.get("search_plan") or {})
    modifications = list(state.get("search_modifications") or [])

    if state.get("auto_approve_plan"):
        return {
            "search_plan_approved": True,
            "current_stage": "approve_search_plan",
            "execution_logs": [
                _log_event(
                    "approve_search_plan",
                    "Search plan approved",
                    "Search plan auto-approved for run.",
                )
            ],
        }

    resume_payload = interrupt(
        {
            "type": "plan_approval",
            "search_plan": plan_dict,
        }
    )

    if isinstance(resume_payload, dict):
        editable_fields = (
            "title_variants",
            "location",
            "country_code",
            "date_range_days",
            "target_postings",
            "keywords",
            "remote_only",
        )
        for field in editable_fields:
            new_val = resume_payload.get(field)
            if new_val is not None and new_val != plan_dict.get(field):
                modifications.append(f"User updated search_plan.{field} -> {new_val}")
                plan_dict[field] = new_val

    validated_plan = SearchPlan.model_validate(plan_dict)
    return {
        "search_plan": validated_plan.model_dump(),
        "search_queries": validated_plan.title_variants,
        "search_plan_approved": True,
        "search_modifications": modifications,
        "current_stage": "approve_search_plan",
        "execution_logs": [
            _log_event(
                "approve_search_plan",
                "Search plan approved",
                f"Approved search plan for {', '.join(validated_plan.title_variants)} in {validated_plan.location}.",
            )
        ],
    }


def fetch_job_postings(state: MarketScoutState) -> dict[str, Any]:
    """Node 7: Fetch real postings via LangChain @tool bound to the LLM + reliable fallback."""
    settings = get_settings()
    plan = SearchPlan.model_validate(state.get("search_plan") or {})
    existing_raw = list(state.get("raw_job_postings") or [])
    sources_used = set(state.get("data_sources_used") or [])
    warnings: list[str] = []
    errors: list[str] = []

    new_postings: list[dict[str, Any]] = []
    executed_queries: set[str] = set()
    per_query_target = max(20, min(150, (plan.target_postings + len(plan.title_variants) - 1) // len(plan.title_variants)))

    def _run_tool_call(tool_name: str, args: dict[str, Any]) -> None:
        tool_map = {t.name: t for t in ALL_JOBS_TOOLS}
        tool_fn = tool_map.get(tool_name)
        if tool_fn is None:
            return
        raw_out = tool_fn.invoke(args)
        try:
            parsed = json.loads(raw_out)
        except ValueError:
            warnings.append(f"Tool '{tool_name}' returned non-JSON output.")
            return

        for w in parsed.get("warnings") or []:
            warnings.append(str(w))

        if parsed.get("status") == "ok":
            sources_used.add(str(parsed.get("source") or tool_name))
            for item in parsed.get("postings") or []:
                new_postings.append(item)
            if args.get("query"):
                executed_queries.add(str(args["query"]).lower())
        elif parsed.get("error"):
            errors.append(f"{tool_name}: {parsed['error']}")

    # Step A: Let the LLM decide tool calls using bound @tool definitions when credentials exist
    active_provider = settings.active_jobs_provider
    primary_tool_name = (
        "search_serpapi_google_jobs"
        if active_provider == "serpapi"
        else "search_adzuna_jobs"
        if active_provider == "adzuna"
        else ""
    )

    if settings.has_llm_credentials() and primary_tool_name:
        primary, _ = get_primary_and_fallback_models(settings)
        if primary is not None:
            try:
                model_with_tools = primary.bind_tools(ALL_JOBS_TOOLS)
                ai_msg = model_with_tools.invoke(
                    [
                        SystemMessage(
                            content=(
                                f"You have access to live jobs API tools. Call `{primary_tool_name}` "
                                "for the planned title variants using the exact country code and location provided."
                            )
                        ),
                        HumanMessage(content=f"Execute this SearchPlan: {plan.model_dump_json()}"),
                    ]
                )
                for tc in getattr(ai_msg, "tool_calls", []) or []:
                    _run_tool_call(tc.get("name", ""), tc.get("args", {}))
            except Exception as exc:
                warnings.append(f"Tool-calling LLM invocation fallback triggered ({type(exc).__name__}).")

    # Step B: Ensure every planned title variant is queried via the active primary @tool
    if primary_tool_name:
        for variant in plan.title_variants:
            if variant.lower() in executed_queries and len(new_postings) >= plan.target_postings:
                continue
            if variant.lower() not in executed_queries:
                _run_tool_call(
                    primary_tool_name,
                    {
                        "query": variant,
                        "location": plan.location,
                        "country": plan.country_code,
                        "max_days_old": plan.date_range_days,
                        "target_results": per_query_target,
                        "remote_only": plan.remote_only,
                    },
                )
    else:
        warnings.append(
            "Neither SERPAPI_API_KEY nor ADZUNA_APP_ID/ADZUNA_APP_KEY are configured."
        )

    # Step C: Fallback to Remotive public API only if primary returned 0 postings & fallback is enabled
    if not new_postings and settings.enable_public_fallback_api:
        _run_tool_call(
            "search_remotive_jobs",
            {"query": plan.title_variants[0], "limit": min(100, plan.target_postings)},
        )

    combined_raw = existing_raw + new_postings

    # Fatal only if zero postings across everything AND an explicit auth/fatal error occurred with no fallback
    fatal = False
    if not combined_raw and errors and not settings.enable_public_fallback_api:
        fatal = True

    return {
        "raw_job_postings": combined_raw,
        "total_fetched_count": len(combined_raw),
        "data_sources_used": sorted(sources_used),
        "fatal_error": fatal,
        "warnings": warnings,
        "errors": errors,
        "current_stage": "fetch_job_postings",
        "execution_logs": [
            _log_event(
                "fetch_job_postings",
                "Fetching job postings",
                f"Attempt #{state.get('search_attempt', 1)}: fetched {len(new_postings)} postings "
                f"(cumulative raw: {len(combined_raw)}).",
            )
        ],
    }


def deduplicate_postings(state: MarketScoutState) -> dict[str, Any]:
    """Node 8: Deduplicate postings and filter for role relevance."""
    raw_dicts = state.get("raw_job_postings") or []
    parsed_postings = [JobPosting.model_validate(item) for item in raw_dicts]

    unique_postings, dups_removed = deduplicate_job_postings(parsed_postings)
    plan = SearchPlan.model_validate(state.get("search_plan") or {"title_variants": [state.get("role", "")]})
    relevant = filter_relevant_postings(
        unique_postings,
        target_titles=plan.title_variants,
        role=state.get("role", ""),
    )

    return {
        "deduplicated_postings": [p.model_dump(mode="json") for p in unique_postings],
        "relevant_postings": [p.model_dump(mode="json") for p in relevant],
        "total_postings": len(relevant),
        "duplicates_removed_count": dups_removed,
        "current_stage": "deduplicate_postings",
        "execution_logs": [
            _log_event(
                "deduplicate_postings",
                "Removing duplicates",
                f"Removed {dups_removed} duplicate(s); kept {len(relevant)} relevant postings out of {len(unique_postings)} unique.",
            )
        ],
    }


def evaluate_posting_volume(state: MarketScoutState) -> dict[str, Any]:
    """Node 9: Evaluate if enough relevant postings exist (Decision B)."""
    settings = get_settings()
    relevant_count = len(state.get("relevant_postings") or [])
    threshold = settings.min_postings_threshold
    sufficient = relevant_count >= threshold

    search_attempt = int(state.get("search_attempt") or 1)
    max_retries = int(state.get("maximum_retries") or 2)
    retries_used = max(0, search_attempt - 1)

    warnings: list[str] = []
    if not sufficient and retries_used >= max_retries:
        msg = (
            f"Only {relevant_count} relevant postings collected after {max_retries} broadening retries "
            f"(target threshold: {threshold}). Proceeding with available data and disclosing thin evidence."
        )
        warnings.append(msg)

    return {
        "volume_sufficient": sufficient,
        "warnings": warnings,
        "current_stage": "evaluate_posting_volume",
        "execution_logs": [
            _log_event(
                "evaluate_posting_volume",
                "Evaluating sample size",
                f"Found {relevant_count} relevant postings (threshold={threshold}, retries_used={retries_used}/{max_retries}).",
                level="warning" if not sufficient else "info",
            )
        ],
    }


def broaden_search(state: MarketScoutState) -> dict[str, Any]:
    """Node 10: Broaden search parameters (max 2 retries) when postings are too few."""
    current_attempt = int(state.get("search_attempt") or 1)
    next_attempt = current_attempt + 1
    plan = SearchPlan.model_validate(state.get("search_plan") or {})
    modifications = list(state.get("search_modifications") or [])

    if current_attempt == 1:
        # Retry 1: double date window & add broader keyword variant
        new_days = min(90, max(plan.date_range_days * 2, 60))
        broad_role = state.get("role", "").split()[-1] if len(state.get("role", "").split()) > 1 else plan.title_variants[0]
        variants = list(dict.fromkeys([*plan.title_variants, broad_role]))[:5]
        plan = plan.model_copy(update={"date_range_days": new_days, "title_variants": variants})
        mod_msg = f"Retry #1: Widened date range to {new_days} days and added '{broad_role}'."
    else:
        # Retry 2: broaden geographic scope to country-wide & maximize window to 90 days
        country_name = plan.country_code.upper()
        plan = plan.model_copy(update={"location": "", "date_range_days": 90})
        mod_msg = f"Retry #2: Broadened geography from '{state.get('location')}' to country-wide ({country_name}) over 90 days."

    modifications.append(mod_msg)

    return {
        "search_attempt": next_attempt,
        "search_plan": plan.model_dump(),
        "search_queries": plan.title_variants,
        "search_modifications": modifications,
        "current_stage": "broaden_search",
        "execution_logs": [
            _log_event("broaden_search", "Broadening search", mod_msg, level="warning")
        ],
    }


def analyse_postings(state: BatchWorkerState) -> dict[str, Any]:
    """Node 11 (Parallel via Send): Analyse a single batch of <=50 postings."""
    settings = get_settings()
    batch_index = state["batch_index"]
    raw_batch = state["postings"]
    postings = [JobPosting.model_validate(p) for p in raw_batch]

    # Try LLM batch extraction when credentials exist; otherwise use deterministic extraction
    if settings.has_llm_credentials() and postings:
        primary, fallback = get_primary_and_fallback_models(settings)
        compact_payload = [
            {
                "job_id": p.job_id,
                "title": p.title,
                "employer": p.employer,
                "location": p.location,
                "description_excerpt": p.description[:400],
            }
            for p in postings
        ]
        llm_out, _ = invoke_structured_safe(
            BatchAnalysisOutput,
            [
                SystemMessage(content=BATCH_ANALYSIS_SYSTEM_PROMPT),
                HumanMessage(
                    content=(
                        f"Target role: {state['role']} in {state['location']}\n"
                        f"Batch index: {batch_index}\n"
                        f"Postings JSON:\n{json.dumps(compact_payload)}"
                    )
                ),
            ],
            primary_model=primary,
            fallback_model=fallback,
        )
        if llm_out is not None and llm_out.postings:
            return {
                "batch_analysis_results": [llm_out.model_copy(update={"batch_index": batch_index}).model_dump()],
            }

    # Deterministic fallback extraction (safe, fast, zero-hallucination)
    extractions: list[PostingSkillExtraction] = []
    for p in postings:
        skills = sorted(extract_deterministic_skills(p.title, p.description))
        extractions.append(
            PostingSkillExtraction(
                job_id=p.job_id,
                extracted_skills=skills,
                detected_work_mode=p.work_mode,
                is_relevant=True,
            )
        )
    fallback_batch = BatchAnalysisOutput(
        batch_index=batch_index,
        postings=extractions,
        batch_themes=[],
    )
    return {
        "batch_analysis_results": [fallback_batch.model_dump()],
    }


def merge_batch_results(state: MarketScoutState) -> dict[str, Any]:
    """Node 12: Merge parallel batch outputs without double-counting postings."""
    raw_batches = state.get("batch_analysis_results") or []
    seen_job_ids: set[str] = set()
    merged_batches: list[BatchAnalysisOutput] = []

    for raw_b in sorted(raw_batches, key=lambda b: b.get("batch_index", 0)):
        batch_obj = BatchAnalysisOutput.model_validate(raw_b)
        unique_items: list[PostingSkillExtraction] = []
        for item in batch_obj.postings:
            if item.job_id not in seen_job_ids:
                seen_job_ids.add(item.job_id)
                unique_items.append(item)
        merged_batches.append(batch_obj.model_copy(update={"postings": unique_items}))

    return {
        "merged_batch_summary": {
            "batch_count": len(merged_batches),
            "postings_processed": len(seen_job_ids),
            "batches": [b.model_dump() for b in merged_batches],
        },
        "current_stage": "merge_batch_results",
        "execution_logs": [
            _log_event(
                "merge_batch_results",
                "Merging batch analysis",
                f"Merged {len(merged_batches)} parallel batch(es) covering {len(seen_job_ids)} unique postings.",
            )
        ],
    }


def calculate_market_metrics(state: MarketScoutState) -> dict[str, Any]:
    """Node 13: Deterministically compute demand, salary, skill, and confidence metrics."""
    settings = get_settings()
    postings = [JobPosting.model_validate(p) for p in (state.get("relevant_postings") or [])]
    merged_batches = [
        BatchAnalysisOutput.model_validate(b)
        for b in (state.get("merged_batch_summary") or {}).get("batches", [])
    ]

    demand = compute_demand_metrics(
        postings=postings,
        total_fetched=int(state.get("total_fetched_count") or len(postings)),
        duplicates_removed=int(state.get("duplicates_removed_count") or 0),
        batch_outputs=merged_batches,
    )
    salary = compute_salary_metrics(
        postings=postings,
        target_currency=state.get("currency") or settings.default_currency,
    )
    skills = aggregate_skills(postings=postings, batch_outputs=merged_batches, top_n=20)

    confidence_info = {
        "thresholds": {
            "HIGH": f">= {settings.confidence_high_min_postings} supporting postings with consistent evidence",
            "MEDIUM": f"{settings.confidence_medium_min_postings}-{settings.confidence_high_min_postings - 1} supporting postings",
            "LOW": f"< {settings.confidence_medium_min_postings} supporting postings (directional only)",
        },
        "overall_sample_confidence": assign_confidence_tag(demand.total_relevant, settings=settings),
        "salary_confidence": assign_confidence_tag(salary.disclosed_count, settings=settings),
    }

    return {
        "market_statistics": demand.model_dump(),
        "salary_statistics": salary.model_dump(),
        "skill_statistics": [s.model_dump() for s in skills],
        "confidence_scores": confidence_info,
        "current_stage": "calculate_market_metrics",
        "execution_logs": [
            _log_event(
                "calculate_market_metrics",
                "Calculating compensation & skills",
                f"Computed stats for {demand.total_relevant} postings, {salary.disclosed_count} disclosed salaries, "
                f"and {len(skills)} normalized skills.",
            )
        ],
    }


def generate_market_brief(state: MarketScoutState) -> dict[str, Any]:
    """Node 14: Generate Pydantic-validated narrative insights grounded in computed metrics."""
    settings = get_settings()
    role = state.get("role", "")
    location = state.get("location", "")
    demand = DemandMetrics.model_validate(state.get("market_statistics") or {})
    salary = SalaryMetrics.model_validate(state.get("salary_statistics") or {})
    skills = [SkillStat.model_validate(s) for s in (state.get("skill_statistics") or [])]
    confidence_info = state.get("confidence_scores") or {}

    warnings: list[str] = []
    narrative: LLMBriefNarrative | None = None

    if settings.has_llm_credentials() and demand.total_relevant > 0:
        primary, fallback = get_primary_and_fallback_models(settings)
        stats_context = {
            "role": role,
            "location": location,
            "demand_metrics": demand.model_dump(),
            "salary_metrics": salary.model_dump(),
            "top_skills": [s.model_dump() for s in skills[:12]],
            "confidence_thresholds": confidence_info.get("thresholds", {}),
        }
        narrative, llm_warnings = invoke_structured_safe(
            LLMBriefNarrative,
            [
                SystemMessage(content=BRIEF_NARRATIVE_SYSTEM_PROMPT),
                HumanMessage(content=f"Verified market statistics:\n{json.dumps(stats_context)}"),
            ],
            primary_model=primary,
            fallback_model=fallback,
        )
        warnings.extend(llm_warnings)

    if narrative is None:
        narrative = build_deterministic_narrative(
            role=role,
            location=location,
            demand=demand,
            salary=salary,
            skills=skills,
            settings=settings,
        )

    return {
        "draft_narrative": narrative.model_dump(),
        "hiring_outlook": narrative.hiring_outlook.model_dump(),
        "warnings": warnings,
        "current_stage": "generate_market_brief",
        "execution_logs": [
            _log_event(
                "generate_market_brief",
                "Generating market brief",
                f"Drafted brief with {len(narrative.insights)} insights and outlook '{narrative.hiring_outlook.label}'.",
            )
        ],
    }


def validate_market_brief(state: MarketScoutState) -> dict[str, Any]:
    """Node 15: Enforce deterministic confidence tags, bounding counts, and compile MarketBrief."""
    settings = get_settings()
    demand = DemandMetrics.model_validate(state.get("market_statistics") or {})
    salary = SalaryMetrics.model_validate(state.get("salary_statistics") or {})
    skills = [SkillStat.model_validate(s) for s in (state.get("skill_statistics") or [])]
    narrative = LLMBriefNarrative.model_validate(state.get("draft_narrative") or {})

    # Clamp supporting_postings <= total_relevant and re-verify deterministic confidence labels
    verified_insights = []
    for ins in narrative.insights:
        clamped_count = min(max(0, ins.supporting_postings), max(0, demand.total_relevant))
        verified_conf = assign_confidence_tag(clamped_count, settings=settings)
        verified_insights.append(
            ins.model_copy(
                update={
                    "supporting_postings": clamped_count,
                    "confidence": verified_conf,
                }
            )
        )

    questions_text = [
        q.get("question", "") for q in (state.get("clarification_questions") or []) if q.get("question")
    ]

    assumptions = list(salary.conversion_assumptions)
    if demand.total_relevant < settings.min_postings_threshold:
        assumptions.append(
            f"Thin sample ({demand.total_relevant} postings) — insights are directional only."
        )

    data_limitations = [
        "Analysis reflects active postings collected via public job APIs during this run, not total market demand.",
    ]
    if salary.disclosure_rate_pct < 50.0:
        data_limitations.append(
            f"Only {salary.disclosure_rate_pct}% of postings disclosed employer-specified pay; non-disclosing roles may differ."
        )
    if "remotive" in (state.get("data_sources_used") or []):
        data_limitations.append(
            "Fallback Remotive source covers remote-only roles and has limited regional salary coverage."
        )

    run_notes = RunNotes(
        original_request=state.get("original_request", ""),
        clarification_questions=questions_text,
        clarification_answers=state.get("clarification_answers") or {},
        search_plan=state.get("search_plan") or {},
        search_modifications=state.get("search_modifications") or [],
        postings_fetched=int(state.get("total_fetched_count") or 0),
        duplicates_removed=int(state.get("duplicates_removed_count") or 0),
        relevant_postings_analysed=demand.total_relevant,
        search_attempts=int(state.get("search_attempt") or 1),
        data_sources=state.get("data_sources_used") or [],
        assumptions=assumptions,
        data_limitations=data_limitations,
        errors=list(dict.fromkeys(state.get("errors") or [])),
        warnings=list(dict.fromkeys(state.get("warnings") or [])),
    )

    brief = MarketBrief(
        thread_id=state.get("thread_id", ""),
        generated_at=utc_now_iso(),
        role=state.get("role", ""),
        location=state.get("location", ""),
        summary=narrative.summary,
        insights=verified_insights,
        recommendations=narrative.recommendations,
        hiring_outlook=narrative.hiring_outlook,
        demand_metrics=demand,
        salary_metrics=salary,
        top_skills=skills,
        run_notes=run_notes,
        confidence_thresholds=(state.get("confidence_scores") or {}).get("thresholds", {}),
    )

    return {
        "final_market_brief": brief.model_dump(mode="json"),
        "current_stage": "validate_market_brief",
        "execution_logs": [
            _log_event(
                "validate_market_brief",
                "Validating market brief",
                "Verified Pydantic schema, confidence thresholds, and posting traceability.",
            )
        ],
    }


def handle_errors(state: MarketScoutState) -> dict[str, Any]:
    """Node 16: Graceful error terminal node when external providers block all data collection."""
    errors = state.get("errors") or ["Unknown error prevented job market data collection."]
    return {
        "current_stage": "failed",
        "execution_logs": [
            _log_event(
                "handle_errors",
                "Error handled",
                f"Stopped safely without fabricating data: {'; '.join(errors)}",
                level="error",
            )
        ],
    }


def finalize_report(state: MarketScoutState, *, store: BaseStore) -> dict[str, Any]:
    """Node 17: Render Markdown report and persist user preferences in LangGraph Store."""
    brief = MarketBrief.model_validate(state.get("final_market_brief") or {})
    markdown_text = render_market_brief_markdown(brief)

    plan = state.get("search_plan") or {}
    save_user_preferences(
        store,
        state.get("user_id") or "default-user",
        {
            "preferred_currency": brief.salary_metrics.target_currency,
            "preferred_country": plan.get("country_code"),
            "preferred_date_range_days": plan.get("date_range_days"),
            "preferred_target_postings": plan.get("target_postings"),
        },
    )

    return {
        "final_markdown": markdown_text,
        "current_stage": "completed",
        "execution_logs": [
            _log_event(
                "finalize_report",
                "Completed",
                f"Generated JSON and Markdown market brief for {brief.role} in {brief.location}.",
            )
        ],
    }
