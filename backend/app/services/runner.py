"""Thread-safe LangGraph execution manager supporting HITL interrupts and live progress."""

from __future__ import annotations

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from langgraph.types import Command

from app.agent.graph import market_scout_graph
from app.agent.state import MarketScoutState
from app.schemas.posting import ClarificationQuestion, JobPosting, SearchPlan
from app.schemas.report import MarketBrief
from app.schemas.request import (
    AnalysisStartRequest,
    AnalysisStatusResponse,
    ExecutionEvent,
    HistoryItem,
)

logger = logging.getLogger(__name__)


class RunRecord:
    """In-memory metadata for tracking live graph execution and history."""

    def __init__(self, thread_id: str, role: str, location: str, created_at: str) -> None:
        self.thread_id = thread_id
        self.role = role
        self.location = location
        self.created_at = created_at
        self.status: str = "running"
        self.current_stage: str = "intake_request"
        self.live_logs: list[dict[str, Any]] = []
        self.lock = threading.Lock()


class AnalysisRunner:
    """Coordinates LangGraph runs, HITL resume commands, and live status snapshots."""

    def __init__(self, graph=None) -> None:
        self.graph = graph or market_scout_graph
        self._runs: dict[str, RunRecord] = {}
        self._registry_lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="scout-runner")

    def _config(self, thread_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": thread_id}}

    def _sync_from_snapshot(self, record: RunRecord) -> None:
        snapshot = self.graph.get_state(self._config(record.thread_id))
        values: dict[str, Any] = snapshot.values or {}

        if values.get("role"):
            record.role = values["role"]
        if values.get("location"):
            record.location = values["location"]

        interrupts = []
        for task in getattr(snapshot, "tasks", ()) or ():
            for intr in getattr(task, "interrupts", ()) or ():
                interrupts.append(intr.value)

        if interrupts:
            intr_val = interrupts[-1]
            intr_type = intr_val.get("type") if isinstance(intr_val, dict) else None
            if intr_type == "clarification":
                record.status = "awaiting_clarification"
                record.current_stage = "Waiting for clarification"
            elif intr_type == "plan_approval":
                record.status = "awaiting_plan_approval"
                record.current_stage = "Waiting for search plan approval"
            return

        if values.get("fatal_error") or values.get("current_stage") == "failed":
            record.status = "failed"
            record.current_stage = "Failed"
        elif values.get("final_market_brief") and values.get("current_stage") == "completed":
            record.status = "completed"
            record.current_stage = "Completed"
        elif not snapshot.next:
            # Graph reached END without fatal_error
            if values.get("final_market_brief"):
                record.status = "completed"
                record.current_stage = "Completed"
            else:
                record.status = "failed"
                record.current_stage = "Stopped unexpectedly"

    def _run_stream(self, record: RunRecord, payload: Any) -> None:
        with record.lock:
            record.status = "running"
            try:
                for event in self.graph.stream(payload, self._config(record.thread_id), stream_mode="updates"):
                    if not isinstance(event, dict):
                        continue
                    for node_name, update in event.items():
                        if node_name == "__interrupt__":
                            continue
                        if isinstance(update, dict):
                            if update.get("current_stage"):
                                record.current_stage = str(update["current_stage"])
                            if update.get("role"):
                                record.role = str(update["role"])
                            if update.get("location"):
                                record.location = str(update["location"])
                            for log_entry in update.get("execution_logs") or []:
                                record.live_logs.append(log_entry)
                self._sync_from_snapshot(record)
            except Exception as exc:
                logger.exception("Graph execution error for thread %s", record.thread_id)
                record.status = "failed"
                record.current_stage = "Failed"
                record.live_logs.append(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "node": "runner",
                        "stage": "Error",
                        "message": str(exc),
                        "level": "error",
                    }
                )

    def start_analysis(self, req: AnalysisStartRequest, background: bool = False) -> AnalysisStatusResponse:
        """Start a new Market Scout execution and pause at the first HITL gate or completion."""
        thread_id = f"scout-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()

        initial_state: MarketScoutState = {
            "thread_id": thread_id,
            "user_id": req.user_id or "default-user",
            "created_at": now,
            "original_request": req.natural_language_request.strip(),
            "role": req.role.strip(),
            "location": req.location.strip(),
            "seniority": req.seniority.strip(),
            "experience": req.experience.strip(),
            "employment_type": req.employment_type.strip(),
            "work_mode": req.work_mode.strip(),
            "currency": req.currency.strip().upper(),
            "additional_requirements": req.additional_requirements.strip(),
            "auto_approve_plan": False,
        }

        record = RunRecord(
            thread_id=thread_id,
            role=req.role.strip() or "Analyzing request...",
            location=req.location.strip() or "",
            created_at=now,
        )
        with self._registry_lock:
            self._runs[thread_id] = record

        if background:
            self._executor.submit(self._run_stream, record, initial_state)
        else:
            # Intake + clarity + planning takes <1s before pausing at interrupt()
            self._run_stream(record, initial_state)

        return self.get_status(thread_id)

    def submit_clarification(self, thread_id: str, answers: dict[str, str]) -> AnalysisStatusResponse:
        """Resume a paused graph at `clarify_with_user` via LangGraph Command(resume=...)."""
        record = self._get_record_or_raise(thread_id)
        if record.status != "awaiting_clarification":
            raise ValueError(f"Thread {thread_id} is not awaiting clarification (status={record.status}).")

        self._run_stream(record, Command(resume={"answers": answers}))
        return self.get_status(thread_id)

    def approve_search_plan(
        self,
        thread_id: str,
        updates: dict[str, Any],
        background: bool = True,
    ) -> AnalysisStatusResponse:
        """Resume a paused graph at `approve_search_plan` via Command(resume=...)."""
        record = self._get_record_or_raise(thread_id)
        if record.status != "awaiting_plan_approval":
            raise ValueError(f"Thread {thread_id} is not awaiting plan approval (status={record.status}).")

        record.status = "running"
        record.current_stage = "Fetching job postings"
        cmd = Command(resume=updates)

        if background:
            self._executor.submit(self._run_stream, record, cmd)
        else:
            self._run_stream(record, cmd)

        return self.get_status(thread_id)

    def _get_record_or_raise(self, thread_id: str) -> RunRecord:
        with self._registry_lock:
            record = self._runs.get(thread_id)
        if record is None:
            raise KeyError(f"Unknown analysis thread_id: {thread_id}")
        return record

    def get_status(self, thread_id: str) -> AnalysisStatusResponse:
        record = self._get_record_or_raise(thread_id)
        snapshot = self.graph.get_state(self._config(thread_id))
        values: dict[str, Any] = snapshot.values or {}

        questions_raw = values.get("clarification_questions") or []
        questions = [ClarificationQuestion.model_validate(q) for q in questions_raw]

        plan_raw = values.get("search_plan")
        plan = SearchPlan.model_validate(plan_raw) if plan_raw else None

        logs_raw = values.get("execution_logs") or record.live_logs
        logs = [ExecutionEvent.model_validate(e) for e in logs_raw]

        return AnalysisStatusResponse(
            thread_id=thread_id,
            status=record.status,  # type: ignore[arg-type]
            current_stage=record.current_stage,
            role=values.get("role") or record.role,
            location=values.get("location") or record.location,
            clarification_questions=questions if record.status == "awaiting_clarification" else [],
            search_plan=plan,
            execution_logs=logs,
            warnings=list(dict.fromkeys(values.get("warnings") or [])),
            errors=list(dict.fromkeys(values.get("errors") or [])),
            postings_count=int(values.get("total_postings") or len(values.get("relevant_postings") or [])),
            search_attempt=int(values.get("search_attempt") or 0),
            has_report=bool(values.get("final_market_brief")),
        )

    def get_search_plan(self, thread_id: str) -> SearchPlan:
        self._get_record_or_raise(thread_id)
        snapshot = self.graph.get_state(self._config(thread_id))
        plan_raw = (snapshot.values or {}).get("search_plan")
        if not plan_raw:
            raise ValueError(f"Search plan not yet generated for thread {thread_id}.")
        return SearchPlan.model_validate(plan_raw)

    def get_report(self, thread_id: str) -> tuple[MarketBrief, str]:
        self._get_record_or_raise(thread_id)
        snapshot = self.graph.get_state(self._config(thread_id))
        values: dict[str, Any] = snapshot.values or {}
        brief_raw = values.get("final_market_brief")
        if not brief_raw:
            raise ValueError(f"Market brief is not ready for thread {thread_id}.")
        brief = MarketBrief.model_validate(brief_raw)
        markdown = str(values.get("final_markdown") or "")
        return brief, markdown

    def get_postings(self, thread_id: str) -> list[JobPosting]:
        self._get_record_or_raise(thread_id)
        snapshot = self.graph.get_state(self._config(thread_id))
        raw = (snapshot.values or {}).get("relevant_postings") or []
        return [JobPosting.model_validate(item) for item in raw]

    def list_history(self) -> list[HistoryItem]:
        with self._registry_lock:
            records = list(self._runs.values())

        items: list[HistoryItem] = []
        for rec in sorted(records, key=lambda r: r.created_at, reverse=True):
            snapshot = self.graph.get_state(self._config(rec.thread_id))
            values: dict[str, Any] = snapshot.values or {}
            brief = values.get("final_market_brief") or {}
            outlook = (brief.get("hiring_outlook") or {}).get("label") if isinstance(brief, dict) else None
            summary = brief.get("summary") if isinstance(brief, dict) else None
            items.append(
                HistoryItem(
                    thread_id=rec.thread_id,
                    role=values.get("role") or rec.role,
                    location=values.get("location") or rec.location,
                    status=rec.status,
                    created_at=rec.created_at,
                    postings_analysed=int(values.get("total_postings") or 0),
                    hiring_outlook=outlook,
                    summary=summary,
                )
            )
        return items

    def get_aggregate_stats(self) -> tuple[int, int]:
        history = self.list_history()
        completed = [h for h in history if h.status == "completed"]
        total_jobs = sum(h.postings_analysed for h in completed)
        return len(completed), total_jobs


_runner = AnalysisRunner()


def get_runner() -> AnalysisRunner:
    return _runner
