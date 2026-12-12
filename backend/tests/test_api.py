"""FastAPI integration tests covering endpoints, HITL resume, postings pagination, and exports."""

from __future__ import annotations

import json
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_synthetic_posting


def test_api_full_hitl_flow_and_exports(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("SERPAPI_API_KEY", "")
    monkeypatch.setenv("JOBS_PROVIDER", "adzuna")
    monkeypatch.setenv("ADZUNA_APP_ID", "test-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "test-key")
    monkeypatch.setenv("ENABLE_PUBLIC_FALLBACK_API", "false")
    from app.config import get_settings

    get_settings.cache_clear()

    from app.agent import nodes

    fixture_postings = [
        make_synthetic_posting(
            i,
            title="Software Engineer",
            employer=f"Austin Tech {i}",
            location="Austin, TX",
            country="US",
            salary_min=110000,
            salary_max=145000,
            salary_currency="USD",
        ).model_dump(mode="json")
        for i in range(1, 15)
    ]

    class FakeTool:
        name = "search_adzuna_jobs"

        def invoke(self, args):
            return json.dumps({"status": "ok", "source": "adzuna_fixture", "postings": fixture_postings, "warnings": []})

    monkeypatch.setattr(nodes, "ALL_JOBS_TOOLS", [FakeTool()])

    client = TestClient(create_app())

    # Health check
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # Validation check on empty start
    bad_start = client.post("/api/analysis/start", json={})
    assert bad_start.status_code == 422

    # Start ambiguous request
    start_res = client.post(
        "/api/analysis/start",
        json={"natural_language_request": "Find Engineer jobs in Texas"},
    )
    assert start_res.status_code == 200
    data = start_res.json()
    thread_id = data["thread_id"]
    assert data["status"] == "awaiting_clarification"
    assert len(data["clarification_questions"]) >= 1

    # Submit clarification
    clarify_res = client.post(
        f"/api/analysis/{thread_id}/clarify",
        json={"answers": {"role_discipline": "Software Engineer", "location_scope": "Austin, TX"}},
    )
    assert clarify_res.status_code == 200
    assert clarify_res.json()["status"] == "awaiting_plan_approval"

    # Repeated clarification submission returns 409 conflict
    dup_clarify = client.post(
        f"/api/analysis/{thread_id}/clarify",
        json={"answers": {"role_discipline": "Software Engineer"}},
    )
    assert dup_clarify.status_code == 409

    # Approve search plan synchronously for test determinism
    approve_res = client.post(
        f"/api/analysis/{thread_id}/approve-plan?sync=true",
        json={"approved": True, "date_range_days": 30, "target_postings": 50},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "completed"

    # Report & postings & exports
    report = client.get(f"/api/analysis/{thread_id}/report")
    assert report.status_code == 200
    assert report.json()["brief"]["demand_metrics"]["total_relevant"] == 14

    postings = client.get(f"/api/analysis/{thread_id}/postings?page=1&page_size=5")
    assert postings.status_code == 200
    assert postings.json()["total"] == 14
    assert len(postings.json()["items"]) == 5

    json_exp = client.get(f"/api/analysis/{thread_id}/export/json")
    assert json_exp.status_code == 200
    assert json_exp.headers["content-type"].startswith("application/json")

    md_exp = client.get(f"/api/analysis/{thread_id}/export/markdown")
    assert md_exp.status_code == 200
    assert "# Talent Market Brief:" in md_exp.text

    # Preferences Store endpoints
    pref_put = client.put("/api/preferences", json={"preferred_currency": "EUR"})
    assert pref_put.status_code == 200
    assert pref_put.json()["preferred_currency"] == "EUR"
