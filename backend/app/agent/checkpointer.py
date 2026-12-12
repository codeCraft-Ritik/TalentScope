"""LangGraph checkpointer (MemorySaver) and long-term Store helpers."""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.store.base import BaseStore
from langgraph.store.memory import InMemoryStore

from app.config import get_settings

# Singleton checkpointer & store for the FastAPI runtime.
# Note: MemorySaver stores thread checkpoints in RAM; restart clears active threads.
_checkpointer = MemorySaver()
_store = InMemoryStore()

PREFERENCES_NAMESPACE = ("talent_market_scout", "user_preferences")


def get_checkpointer() -> MemorySaver:
    """Return the shared MemorySaver instance."""
    return _checkpointer


def get_store() -> InMemoryStore:
    """Return the shared LangGraph InMemoryStore for cross-run user preferences."""
    return _store


def load_user_preferences(store: BaseStore | None, user_id: str) -> dict[str, Any]:
    """Load persisted user preferences (currency, country, date range) from LangGraph Store."""
    settings = get_settings()
    defaults: dict[str, Any] = {
        "preferred_currency": settings.default_currency,
        "preferred_country": settings.adzuna_default_country,
        "preferred_date_range_days": settings.default_date_range_days,
        "preferred_target_postings": settings.default_target_postings,
        "has_saved_preferences": False,
    }
    if store is None or not user_id:
        return defaults

    try:
        item = store.get(PREFERENCES_NAMESPACE, user_id)
        if item and isinstance(item.value, dict):
            return {**defaults, **item.value, "has_saved_preferences": True}
    except Exception:
        pass
    return defaults


def save_user_preferences(store: BaseStore | None, user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    """Persist updated user preferences in LangGraph Store."""
    current = load_user_preferences(store, user_id)
    cleaned = {k: v for k, v in updates.items() if v is not None and v != ""}
    merged = {**current, **cleaned}
    if store is not None and user_id:
        store.put(PREFERENCES_NAMESPACE, user_id, merged)
    return merged
