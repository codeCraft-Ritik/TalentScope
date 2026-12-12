"""Compiled LangGraph StateGraph wiring nodes, conditional edges, HITL, and Send."""

from __future__ import annotations

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.store.base import BaseStore

from app.agent.checkpointer import get_checkpointer, get_store
from app.agent.nodes import (
    analyse_postings,
    approve_search_plan,
    assess_request_clarity,
    broaden_search,
    calculate_market_metrics,
    clarify_with_user,
    deduplicate_postings,
    evaluate_posting_volume,
    fetch_job_postings,
    finalize_report,
    generate_market_brief,
    handle_errors,
    intake_request,
    merge_batch_results,
    plan_job_search,
    validate_clarification,
    validate_market_brief,
)
from app.agent.routing import (
    route_after_brief,
    route_after_clarity,
    route_after_fetch,
    route_after_volume_check,
)
from app.agent.state import MarketScoutState


def build_market_scout_graph(
    checkpointer: BaseCheckpointSaver | None = None,
    store: BaseStore | None = None,
):
    """Construct and compile the Talent Market Scout StateGraph."""
    builder = StateGraph(MarketScoutState)

    # Register nodes
    builder.add_node("intake_request", intake_request)
    builder.add_node("assess_request_clarity", assess_request_clarity)
    builder.add_node("clarify_with_user", clarify_with_user)
    builder.add_node("validate_clarification", validate_clarification)
    builder.add_node("plan_job_search", plan_job_search)
    builder.add_node("approve_search_plan", approve_search_plan)
    builder.add_node("fetch_job_postings", fetch_job_postings)
    builder.add_node("deduplicate_postings", deduplicate_postings)
    builder.add_node("evaluate_posting_volume", evaluate_posting_volume)
    builder.add_node("broaden_search", broaden_search)
    builder.add_node("analyse_postings", analyse_postings)
    builder.add_node("merge_batch_results", merge_batch_results)
    builder.add_node("calculate_market_metrics", calculate_market_metrics)
    builder.add_node("generate_market_brief", generate_market_brief)
    builder.add_node("validate_market_brief", validate_market_brief)
    builder.add_node("handle_errors", handle_errors)
    builder.add_node("finalize_report", finalize_report)

    # Core linear edges & conditional routing
    builder.add_edge(START, "intake_request")
    builder.add_edge("intake_request", "assess_request_clarity")

    # Decision A: clear -> plan_job_search, ambiguous -> clarify_with_user
    builder.add_conditional_edges(
        "assess_request_clarity",
        route_after_clarity,
        {
            "plan_job_search": "plan_job_search",
            "clarify_with_user": "clarify_with_user",
        },
    )
    builder.add_edge("clarify_with_user", "validate_clarification")
    builder.add_edge("validate_clarification", "plan_job_search")

    # Search plan approval (HITL Pause #2) -> fetch postings
    builder.add_edge("plan_job_search", "approve_search_plan")
    builder.add_edge("approve_search_plan", "fetch_job_postings")

    builder.add_conditional_edges(
        "fetch_job_postings",
        route_after_fetch,
        {
            "handle_errors": "handle_errors",
            "deduplicate_postings": "deduplicate_postings",
        },
    )
    builder.add_edge("deduplicate_postings", "evaluate_posting_volume")

    # Decision B: broaden (up to 2 retries) or parallel Send() to analyse_postings
    builder.add_conditional_edges(
        "evaluate_posting_volume",
        route_after_volume_check,
        ["broaden_search", "analyse_postings", "merge_batch_results"],
    )
    builder.add_edge("broaden_search", "fetch_job_postings")

    # Parallel batch fan-in -> deterministic calculations -> structured brief
    builder.add_edge("analyse_postings", "merge_batch_results")
    builder.add_edge("merge_batch_results", "calculate_market_metrics")
    builder.add_edge("calculate_market_metrics", "generate_market_brief")

    builder.add_conditional_edges(
        "generate_market_brief",
        route_after_brief,
        {
            "handle_errors": "handle_errors",
            "validate_market_brief": "validate_market_brief",
        },
    )
    builder.add_edge("validate_market_brief", "finalize_report")
    builder.add_edge("finalize_report", END)
    builder.add_edge("handle_errors", END)

    return builder.compile(
        checkpointer=checkpointer or get_checkpointer(),
        store=store or get_store(),
    )


# Default compiled graph used by the API runner
market_scout_graph = build_market_scout_graph()
