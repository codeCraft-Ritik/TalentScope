"""Conditional edge routing functions for the Talent Market Scout StateGraph."""

from __future__ import annotations

from typing import Union

from langgraph.types import Send

from app.agent.state import MarketScoutState
from app.config import get_settings


def route_after_clarity(state: MarketScoutState) -> str:
    """Decision A: Skip clarification if request is clear, otherwise pause at clarify_with_user."""
    if state.get("request_is_clear"):
        return "plan_job_search"
    return "clarify_with_user"


def route_after_fetch(state: MarketScoutState) -> str:
    """Route to error handler if fetching suffered a fatal unrecoverable error."""
    if state.get("fatal_error"):
        return "handle_errors"
    return "deduplicate_postings"


def _dispatch_batches(state: MarketScoutState) -> Union[str, list[Send]]:
    postings = state.get("relevant_postings") or []
    if not postings:
        return "merge_batch_results"

    batch_size = get_settings().batch_size
    sends: list[Send] = []
    for idx, start in enumerate(range(0, len(postings), batch_size)):
        chunk = postings[start : start + batch_size]
        sends.append(
            Send(
                "analyse_postings",
                {
                    "batch_index": idx,
                    "role": state.get("role", ""),
                    "location": state.get("location", ""),
                    "postings": chunk,
                },
            )
        )
    return sends


def route_after_volume_check(state: MarketScoutState) -> Union[str, list[Send]]:
    """Decision B: Broaden search (max 2 retries) or fan out parallel batch analysis via Send."""
    if state.get("volume_sufficient"):
        return _dispatch_batches(state)

    search_attempt = int(state.get("search_attempt") or 1)
    max_retries = int(state.get("maximum_retries") or 2)
    retries_used = max(0, search_attempt - 1)

    if retries_used < max_retries:
        return "broaden_search"
    return _dispatch_batches(state)


def route_after_brief(state: MarketScoutState) -> str:
    """Route to validation or error handling after brief generation."""
    if state.get("fatal_error"):
        return "handle_errors"
    return "validate_market_brief"
