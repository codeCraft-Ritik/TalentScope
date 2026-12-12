"""End-to-end LangGraph workflow tests: clear path, ambiguous HITL, retries, >200 Send batching."""

from __future__ import annotations

import json

from langgraph.checkpoint.memory import MemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from app.agent.graph import build_market_scout_graph
from app.schemas.report import MarketBrief
from tests.conftest import make_synthetic_posting


def _patch_offline_config(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("SERPAPI_API_KEY", "")
    monkeypatch.setenv("JOBS_PROVIDER", "adzuna")
    monkeypatch.setenv("ADZUNA_APP_ID", "test-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "test-key")
    monkeypatch.setenv("ENABLE_PUBLIC_FALLBACK_API", "false")
    from app.config import get_settings

    get_settings.cache_clear()


def test_clear_request_skips_clarification_and_processes_over_200_postings(monkeypatch, large_posting_batch):
    """Test A: Clear request ('Data Analyst, Bangalore') + >200 postings via Send() batches."""
    _patch_offline_config(monkeypatch)

    # Return 225 postings from the Adzuna @tool
    from app.agent import nodes

    class FakeTool:
        name = "search_adzuna_jobs"

        def invoke(self, args):
            return json.dumps(
                {
                    "status": "ok",
                    "source": "adzuna_fixture",
                    "postings": large_posting_batch,
                    "warnings": [],
                }
            )

    monkeypatch.setattr(nodes, "ALL_JOBS_TOOLS", [FakeTool()])

    graph = build_market_scout_graph(checkpointer=MemorySaver(), store=InMemoryStore())
    cfg = {"configurable": {"thread_id": "test-clear-200"}}

    # Step 1: Clear request skips clarify_with_user and pauses at approve_search_plan
    res1 = graph.invoke(
        {
            "thread_id": "test-clear-200",
            "original_request": "Find Data Analyst jobs in Bangalore.",
            "role": "Data Analyst",
            "location": "Bangalore",
        },
        cfg,
    )
    assert res1["request_is_clear"] is True
    assert "__interrupt__" in res1
    assert res1["__interrupt__"][0].value["type"] == "plan_approval"

    # Step 2: Approve & edit target postings to 250 -> resumes and runs parallel Send() batches
    res2 = graph.invoke(Command(resume={"approved": True, "target_postings": 250}), cfg)
    assert res2["current_stage"] == "completed"
    assert res2["merged_batch_summary"]["batch_count"] >= 5  # 225 / 50 = 5 parallel batches
    assert res2["merged_batch_summary"]["postings_processed"] == 225

    brief = MarketBrief.model_validate(res2["final_market_brief"])
    assert brief.demand_metrics.total_relevant == 225
    assert brief.hiring_outlook.label in {"Favourable", "Competitive", "Hard to fill"}
    assert "Bangalore" in brief.location
    assert len(res2["final_markdown"]) > 100


def test_ambiguous_request_triggers_hitl_clarify_and_resumes_same_thread(monkeypatch):
    """Test B: Ambiguous request ('Engineer, Texas') pauses, resumes via Command(resume=...), and completes."""
    _patch_offline_config(monkeypatch)
    from app.agent import nodes

    sample_postings = [
        make_synthetic_posting(
            i,
            title="Software Engineer",
            employer=f"Austin Engineering {i}",
            location="Austin, Texas",
            country="US",
            salary_min=120000,
            salary_max=150000,
            salary_currency="USD",
            description="Python, React, PostgreSQL, Docker, AWS",
        ).model_dump(mode="json")
        for i in range(1, 16)
    ]

    class FakeTool:
        name = "search_adzuna_jobs"

        def invoke(self, args):
            return json.dumps({"status": "ok", "source": "adzuna_fixture", "postings": sample_postings, "warnings": []})

    monkeypatch.setattr(nodes, "ALL_JOBS_TOOLS", [FakeTool()])

    graph = build_market_scout_graph(checkpointer=MemorySaver(), store=InMemoryStore())
    cfg = {"configurable": {"thread_id": "test-ambig-texas"}}

    # Step 1: Ambiguous request pauses at clarify_with_user
    res1 = graph.invoke(
        {
            "thread_id": "test-ambig-texas",
            "original_request": "Find Engineer jobs in Texas.",
            "role": "Engineer",
            "location": "Texas",
        },
        cfg,
    )
    assert res1["request_is_clear"] is False
    assert "__interrupt__" in res1
    intr = res1["__interrupt__"][0].value
    assert intr["type"] == "clarification"
    assert 1 <= len(intr["questions"]) <= 3

    # Step 2: Submit clarification answers via Command(resume=...) on same thread_id
    res2 = graph.invoke(
        Command(
            resume={
                "answers": {
                    "role_discipline": "Software Engineer",
                    "location_scope": "Austin, TX",
                    "seniority_and_mode": "Mid-level, Hybrid",
                }
            }
        ),
        cfg,
    )
    assert res2["role"] == "Software Engineer"
    assert res2["location"] == "Austin, TX"
    assert res2["__interrupt__"][0].value["type"] == "plan_approval"

    # Step 3: Approve plan
    res3 = graph.invoke(Command(resume={"approved": True}), cfg)
    assert res3["current_stage"] == "completed"
    brief = MarketBrief.model_validate(res3["final_market_brief"])
    assert len(brief.run_notes.clarification_questions) >= 1
    assert brief.run_notes.clarification_answers["role_discipline"] == "Software Engineer"


def test_broaden_search_stops_after_two_retries_on_niche_role(monkeypatch):
    """Verify Decision B retries strictly at most TWICE when postings are below threshold."""
    _patch_offline_config(monkeypatch)
    from app.agent import nodes

    # Return only 2 postings every time (below MIN_POSTINGS_THRESHOLD=10)
    tiny_postings = [
        make_synthetic_posting(1, title="Quantum Compiler Architect", location="Boise, ID").model_dump(mode="json"),
        make_synthetic_posting(2, title="Quantum Compiler Architect", location="Boise, ID").model_dump(mode="json"),
    ]

    class FakeTool:
        name = "search_adzuna_jobs"

        def invoke(self, args):
            return json.dumps({"status": "ok", "source": "adzuna_fixture", "postings": tiny_postings, "warnings": []})

    monkeypatch.setattr(nodes, "ALL_JOBS_TOOLS", [FakeTool()])

    graph = build_market_scout_graph(checkpointer=MemorySaver(), store=InMemoryStore())
    cfg = {"configurable": {"thread_id": "test-niche-retry"}}

    res = graph.invoke(
        {
            "thread_id": "test-niche-retry",
            "original_request": "Quantum Compiler Architect in Boise, ID",
            "role": "Quantum Compiler Architect",
            "location": "Boise, ID",
            "auto_approve_plan": True,
        },
        cfg,
    )
    assert res["current_stage"] == "completed"
    # Attempt 1 + 2 broadening retries = 3 total attempts
    assert res["search_attempt"] == 3
    brief = MarketBrief.model_validate(res["final_market_brief"])
    assert brief.run_notes.search_attempts == 3
    assert any("thin" in w.lower() or "broadening retries" in w.lower() for w in brief.run_notes.warnings)


def test_vague_clarification_answers_do_not_loop_and_zero_postings_complete_honestly(monkeypatch):
    """Vague answers ('any') and 0 postings should resolve safely without loops or fabricated stats."""
    _patch_offline_config(monkeypatch)
    from app.agent import nodes

    class EmptyTool:
        name = "search_adzuna_jobs"

        def invoke(self, args):
            return json.dumps({"status": "ok", "source": "adzuna_fixture", "postings": [], "warnings": []})

    monkeypatch.setattr(nodes, "ALL_JOBS_TOOLS", [EmptyTool()])

    graph = build_market_scout_graph(checkpointer=MemorySaver(), store=InMemoryStore())
    cfg = {"configurable": {"thread_id": "test-vague-zero"}}

    res1 = graph.invoke(
        {"thread_id": "test-vague-zero", "original_request": "Engineer in Texas", "role": "Engineer", "location": "Texas"},
        cfg,
    )
    assert res1["__interrupt__"][0].value["type"] == "clarification"

    # Submit vague answers
    res2 = graph.invoke(
        Command(resume={"answers": {"role_discipline": "any", "location_scope": "whatever"}}),
        cfg,
    )
    assert res2["__interrupt__"][0].value["type"] == "plan_approval"

    res3 = graph.invoke(Command(resume={"approved": True}), cfg)
    assert res3["current_stage"] == "completed"
    brief = MarketBrief.model_validate(res3["final_market_brief"])
    assert brief.demand_metrics.total_relevant == 0
    assert brief.hiring_outlook.label == "Hard to fill"


def test_structured_output_fallback_on_malformed_llm_response():
    """Verify invoke_structured_safe retries and uses fallback model when primary fails."""
    from langchain_core.messages import HumanMessage
    from app.schemas.report import LLMBriefNarrative
    from app.services.llm import invoke_structured_safe

    class BrokenModel:
        def with_structured_output(self, schema):
            class Runner:
                def invoke(self, msgs):
                    raise ValueError("Malformed JSON from primary LLM")
            return Runner()

    class GoodFallbackModel:
        def with_structured_output(self, schema):
            class Runner:
                def invoke(self, msgs):
                    return {
                        "summary": "Fallback brief summary.",
                        "insights": [
                            {"finding": "F1", "confidence": "LOW", "supporting_postings": 2, "evidence": "E1", "caveat": "C1"},
                            {"finding": "F2", "confidence": "LOW", "supporting_postings": 2, "evidence": "E2", "caveat": "C2"},
                        ],
                        "recommendations": {
                            "suggested_job_title": "Data Analyst",
                            "recommended_salary_band": "N/A",
                            "top_skills_to_highlight": ["SQL"],
                            "reasoning": "Fallback",
                        },
                        "hiring_outlook": {"label": "Competitive", "one_line_reason": "Balanced demand."},
                    }
            return Runner()

    result, warnings = invoke_structured_safe(
        LLMBriefNarrative,
        [HumanMessage(content="test")],
        primary_model=BrokenModel(),  # type: ignore[arg-type]
        fallback_model=GoodFallbackModel(),  # type: ignore[arg-type]
    )
    assert result is not None
    assert result.summary == "Fallback brief summary."
    assert any("fallback" in w.lower() for w in warnings)
