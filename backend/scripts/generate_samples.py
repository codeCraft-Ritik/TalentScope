"""Generate Sample A (clear request) and Sample B (ambiguous HITL request) through the real LangGraph graph.

If live Adzuna credentials are present in the environment, live postings are used.
Otherwise, clearly labeled synthetic test fixtures are injected via the Jobs API tool
and transparently disclosed in the generated run notes.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from langgraph.checkpoint.memory import MemorySaver  # noqa: E402
from langgraph.store.memory import InMemoryStore  # noqa: E402
from langgraph.types import Command  # noqa: E402

from app.agent import nodes  # noqa: E402
from app.agent.graph import build_market_scout_graph  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.schemas.posting import JobPosting  # noqa: E402


def _synthetic_bangalore_postings() -> list[dict]:
    now = datetime.now(timezone.utc)
    employers = [
        "Flipkart", "Swiggy", "Razorpay", "PhonePe", "Atlassian",
        "Meesho", "CRED", "Zomato", "Walmart Global Tech", "Target India",
        "Paytm", "Myntra", "Udaan", "Freshworks",
    ]
    descriptions = [
        "Seeking Data Analyst with strong SQL, Python, Postgres, and Tableau for funnel and retention analysis.",
        "Build executive dashboards in Power BI and Looker; requires SQL, Excel, and Snowflake.",
        "Product analytics role using Python, Pandas, PostgreSQL, A/B testing, and dbt.",
        "Analyze marketplace metrics with SQL, BigQuery, Apache Airflow, and Excel.",
    ]
    rows: list[dict] = []
    for i in range(1, 33):
        sal_disclosed = i % 3 != 0
        p = JobPosting(
            job_id=f"sample-blr-{i}",
            title="Senior Data Analyst" if i % 4 == 0 else "Data Analyst",
            normalized_title="senior data analyst" if i % 4 == 0 else "data analyst",
            employer=f"{employers[i % len(employers)]} ({(i // len(employers)) + 1})",
            location="Bangalore, Karnataka",
            country="IN",
            description=descriptions[i % len(descriptions)],
            url=f"https://example.test/sample-blr/{i}",
            posted_at=now - timedelta(days=i % 21),
            posted_days_ago=i % 21,
            salary_min=900000.0 + (i % 6) * 150000 if sal_disclosed else None,
            salary_max=1400000.0 + (i % 6) * 200000 if sal_disclosed else None,
            salary_currency="INR",
            salary_period="annual" if sal_disclosed else "unknown",
            salary_is_predicted=False,
            employment_type="permanent / full_time",
            work_mode=("hybrid" if i % 2 == 0 else "onsite"),
            source="synthetic_test_fixture",
        )
        rows.append(p.model_dump(mode="json"))
    # Include 2 intentional duplicates to demonstrate deduplication in sample output
    rows.append(dict(rows[0]))
    rows.append({**rows[1], "job_id": "sample-blr-dup-url"})
    return rows


def _synthetic_texas_postings() -> list[dict]:
    now = datetime.now(timezone.utc)
    employers = [
        "Atlassian Austin", "Indeed", "Oracle", "Dell Technologies",
        "Charles Schwab", "Visa Austin", "Whole Foods Tech", "Cloudflare",
        "H-E-B Digital", "Toast", "Scale AI", "Datadog",
    ]
    descriptions = [
        "Full-stack Software Engineer building TypeScript, React.js, Node.js, and PostgreSQL microservices on AWS.",
        "Backend Software Engineer using Python, FastAPI, Docker, Kubernetes, and PostgreSQL.",
        "Platform Engineer working with Go, REST APIs, Terraform, CI/CD, and AWS.",
        "Software Engineer with Java, Spring Boot, Kafka, PostgreSQL, and React.",
    ]
    rows: list[dict] = []
    for i in range(1, 29):
        is_hourly = i % 5 == 0
        sal_disclosed = i % 4 != 0
        p = JobPosting(
            job_id=f"sample-tx-{i}",
            title="Senior Software Engineer" if i % 3 == 0 else "Software Engineer",
            normalized_title="senior software engineer" if i % 3 == 0 else "software engineer",
            employer=f"{employers[i % len(employers)]} Team {(i // len(employers)) + 1}",
            location="Austin, Texas",
            country="US",
            description=descriptions[i % len(descriptions)],
            url=f"https://example.test/sample-tx/{i}",
            posted_at=now - timedelta(days=i % 18),
            posted_days_ago=i % 18,
            salary_min=(65.0 if is_hourly else 115000.0 + (i % 5) * 10000) if sal_disclosed else None,
            salary_max=(80.0 if is_hourly else 145000.0 + (i % 5) * 12000) if sal_disclosed else None,
            salary_currency="USD",
            salary_period=("hourly" if is_hourly else "annual") if sal_disclosed else "unknown",
            salary_is_predicted=False,
            employment_type="contract" if is_hourly else "permanent / full_time",
            work_mode=("hybrid" if i % 2 == 0 else "remote"),
            source="synthetic_test_fixture",
        )
        rows.append(p.model_dump(mode="json"))
    return rows


def _write_sample_bundle(folder: Path, final_state: dict, is_fixture: bool) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    brief = final_state["final_market_brief"]
    markdown = final_state["final_markdown"]
    postings = final_state.get("relevant_postings", [])

    (folder / "market_brief.json").write_text(json.dumps(brief, indent=2), encoding="utf-8")
    (folder / "market_brief.md").write_text(markdown, encoding="utf-8")
    (folder / "supporting_postings.json").write_text(json.dumps(postings, indent=2), encoding="utf-8")

    notes = brief["run_notes"]
    sources_str = ", ".join(notes.get("data_sources", [])) or "live"
    mode_label = (
        "SYNTHETIC TEST FIXTURE (No live jobs API credentials present)"
        if is_fixture
        else f"LIVE JOBS API ({sources_str})"
    )
    run_notes_lines = [
        f"# Run Notes: {brief['role']} — {brief['location']}",
        "",
        f"- **Data Mode:** {mode_label}",
        f"- **Thread ID:** `{brief['thread_id']}`",
        f"- **Original Request:** {notes['original_request']}",
        f"- **Search Attempts:** {notes['search_attempts']}",
        f"- **Postings Fetched:** {notes['postings_fetched']}",
        f"- **Duplicates Removed:** {notes['duplicates_removed']}",
        f"- **Relevant Postings Analysed:** {notes['relevant_postings_analysed']}",
        "",
        "## Clarifications",
    ]
    if notes["clarification_questions"]:
        for q in notes["clarification_questions"]:
            run_notes_lines.append(f"- Q: {q}")
        for k, v in notes["clarification_answers"].items():
            run_notes_lines.append(f"- A (`{k}`): {v}")
    else:
        run_notes_lines.append("- None (request was assessed as clear; clarification pause skipped).")

    run_notes_lines.extend(["", "## Search Plan & Modifications"])
    run_notes_lines.append("```json")
    run_notes_lines.append(json.dumps(notes["search_plan"], indent=2))
    run_notes_lines.append("```")
    if notes["search_modifications"]:
        for m in notes["search_modifications"]:
            run_notes_lines.append(f"- {m}")

    run_notes_lines.extend(["", "## Execution Log"])
    for ev in final_state.get("execution_logs", []):
        run_notes_lines.append(f"- `[{ev['node']}]` {ev['message']}")

    (folder / "run_notes.md").write_text("\n".join(run_notes_lines) + "\n", encoding="utf-8")


def main() -> None:
    settings = get_settings()
    use_fixture = not (settings.has_serpapi_credentials or settings.has_adzuna_credentials)

    if use_fixture:
        os.environ["ADZUNA_APP_ID"] = "fixture-mode"
        os.environ["ADZUNA_APP_KEY"] = "fixture-mode"
        os.environ["ENABLE_PUBLIC_FALLBACK_API"] = "false"
        get_settings.cache_clear()

    # Sample A: Clear Request ("Data Analyst, Bangalore")
    if use_fixture:
        class ClearFixtureTool:
            name = "search_adzuna_jobs"

            def invoke(self, args):
                return json.dumps(
                    {
                        "status": "ok",
                        "source": "synthetic_test_fixture",
                        "postings": _synthetic_bangalore_postings(),
                        "warnings": ["Generated with synthetic test fixture because ADZUNA_APP_ID/KEY were unset."],
                    }
                )

        nodes.ALL_JOBS_TOOLS = [ClearFixtureTool()]

    graph_a = build_market_scout_graph(checkpointer=MemorySaver(), store=InMemoryStore())
    cfg_a = {"configurable": {"thread_id": "sample-clear-blr"}}
    res_a1 = graph_a.invoke(
        {
            "thread_id": "sample-clear-blr",
            "original_request": "Find Data Analyst jobs in Bangalore.",
            "role": "Data Analyst",
            "location": "Bangalore",
            "currency": "INR",
        },
        cfg_a,
    )
    assert res_a1["request_is_clear"] is True
    res_a2 = graph_a.invoke(Command(resume={"approved": True}), cfg_a)
    _write_sample_bundle(ROOT / "samples" / "clear_request", res_a2, is_fixture=use_fixture)

    # Sample B: Ambiguous Request ("Engineer, Texas")
    if use_fixture:
        class AmbigFixtureTool:
            name = "search_adzuna_jobs"

            def invoke(self, args):
                return json.dumps(
                    {
                        "status": "ok",
                        "source": "synthetic_test_fixture",
                        "postings": _synthetic_texas_postings(),
                        "warnings": ["Generated with synthetic test fixture because ADZUNA_APP_ID/KEY were unset."],
                    }
                )

        nodes.ALL_JOBS_TOOLS = [AmbigFixtureTool()]

    graph_b = build_market_scout_graph(checkpointer=MemorySaver(), store=InMemoryStore())
    cfg_b = {"configurable": {"thread_id": "sample-ambig-tx"}}
    res_b1 = graph_b.invoke(
        {
            "thread_id": "sample-ambig-tx",
            "original_request": "Find Engineer jobs in Texas.",
            "role": "Engineer",
            "location": "Texas",
            "currency": "USD",
        },
        cfg_b,
    )
    assert res_b1["request_is_clear"] is False
    res_b2 = graph_b.invoke(
        Command(
            resume={
                "answers": {
                    "role_discipline": "Software Engineer",
                    "location_scope": "Austin, TX",
                    "seniority_and_mode": "Mid-level (3-5 yrs), Hybrid",
                }
            }
        ),
        cfg_b,
    )
    res_b3 = graph_b.invoke(
        Command(resume={"approved": True, "date_range_days": 30, "target_postings": 100}),
        cfg_b,
    )
    _write_sample_bundle(ROOT / "samples" / "ambiguous_request", res_b3, is_fixture=use_fixture)
    print("Samples generated successfully (fixture_mode=" + str(use_fixture) + ").")


if __name__ == "__main__":
    main()
