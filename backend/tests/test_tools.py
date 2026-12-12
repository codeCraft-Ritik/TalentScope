"""Unit tests for the Adzuna & Remotive LangChain @tool integrations."""

from __future__ import annotations

import json
import httpx
import pytest

from app.tools import jobs_api


def test_normalize_adzuna_posting_handles_valid_and_malformed():
    raw_valid = {
        "id": "998877",
        "title": "Senior Data Analyst",
        "company": {"display_name": "Joveo"},
        "location": {"display_name": "Bangalore, India"},
        "description": "SQL, Python, and Tableau required. Hybrid role.",
        "redirect_url": "https://www.adzuna.in/land/ad/998877",
        "created": "2026-12-10T10:00:00Z",
        "salary_min": 1400000,
        "salary_max": 1900000,
        "salary_is_predicted": "0",
        "contract_time": "full_time",
    }
    p = jobs_api.normalize_adzuna_posting(raw_valid, "in")
    assert p is not None
    assert p.job_id == "998877"
    assert p.employer == "Joveo"
    assert p.salary_currency == "INR"
    assert p.work_mode == "hybrid"
    assert p.salary_period == "annual"

    # Malformed items return None instead of crashing
    assert jobs_api.normalize_adzuna_posting({}, "us") is None
    assert jobs_api.normalize_adzuna_posting("not-a-dict", "us") is None  # type: ignore[arg-type]


def test_search_adzuna_tool_retries_on_rate_limit_and_returns_postings(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "test-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "test-key")
    from app.config import get_settings

    get_settings.cache_clear()

    calls = {"count": 0}

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    def fake_get(self, url, params=None):
        calls["count"] += 1
        if calls["count"] == 1:
            return FakeResp(429, {"error": "rate limit"})
        return FakeResp(
            200,
            {
                "count": 1,
                "results": [
                    {
                        "id": "adz-1",
                        "title": "Data Analyst",
                        "company": {"display_name": "DataCo"},
                        "location": {"display_name": "Austin, Texas"},
                        "description": "SQL and Python",
                        "redirect_url": "https://adzuna.com/1",
                        "salary_min": 85000,
                        "salary_max": 105000,
                        "salary_is_predicted": "0",
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx.Client, "get", fake_get)

    raw_json = jobs_api.search_adzuna_jobs.invoke(
        {"query": "Data Analyst", "location": "Austin, TX", "country": "us", "target_results": 10}
    )
    parsed = json.loads(raw_json)
    assert parsed["status"] == "ok"
    assert parsed["fetched_count"] == 1
    assert calls["count"] == 2
    get_settings.cache_clear()


def test_search_adzuna_tool_handles_invalid_credentials(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "bad-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "bad-key")
    from app.config import get_settings

    get_settings.cache_clear()

    class FakeAuthResp:
        status_code = 401
        text = "Unauthorized"

    monkeypatch.setattr(httpx.Client, "get", lambda self, url, params=None: FakeAuthResp())
    raw_json = jobs_api.search_adzuna_jobs.invoke({"query": "Data Analyst", "location": "Austin", "country": "us"})
    parsed = json.loads(raw_json)
    assert parsed["status"] == "error"
    assert "authentication failed" in parsed["error"].lower()
    get_settings.cache_clear()


def test_normalize_serpapi_google_jobs_posting_parses_salary_and_recency():
    raw_google_job = {
        "job_id": "gjobs-101",
        "title": "Senior Data Analyst",
        "company_name": "Joveo",
        "location": "Bengaluru, Karnataka, India",
        "via": "via LinkedIn",
        "description": "SQL, Python, PostgreSQL, and Tableau. Hybrid role.",
        "apply_options": [{"title": "Apply on LinkedIn", "link": "https://linkedin.com/jobs/101"}],
        "detected_extensions": {
            "posted_at": "4 days ago",
            "salary": "₹12L–₹18L a year",
            "schedule_type": "Full-time",
            "work_from_home": False,
        },
    }
    p = jobs_api.normalize_serpapi_posting(raw_google_job, "in")
    assert p is not None
    assert p.job_id == "gjobs-101"
    assert p.employer == "Joveo"
    assert p.salary_currency == "INR"
    assert p.salary_period == "annual"
    assert p.salary_min == 1_200_000.0
    assert p.salary_max == 1_800_000.0
    assert p.posted_days_ago == 4
    assert p.work_mode == "hybrid"
    assert p.source == "google_jobs (LinkedIn)"


def test_search_serpapi_google_jobs_tool_paginates_and_retries(monkeypatch):
    monkeypatch.setenv("SERPAPI_API_KEY", "serp-test-key")
    monkeypatch.setenv("JOBS_PROVIDER", "serpapi")
    from app.config import get_settings

    get_settings.cache_clear()

    calls = {"count": 0}

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    def fake_get(self, url, params=None):
        calls["count"] += 1
        if calls["count"] == 1:
            return FakeResp(429, {"error": "rate limit"})
        if not params.get("next_page_token"):
            return FakeResp(
                200,
                {
                    "jobs_results": [
                        {
                            "job_id": "g-1",
                            "title": "Data Analyst",
                            "company_name": "Corp A",
                            "location": "Austin, TX",
                            "description": "SQL and Python",
                            "detected_extensions": {"salary": "$55-$70 an hour", "posted_at": "2 days ago"},
                        }
                    ],
                    "serpapi_pagination": {"next_page_token": "tok-page-2"},
                },
            )
        return FakeResp(
            200,
            {
                "jobs_results": [
                    {
                        "job_id": "g-2",
                        "title": "BI Data Analyst",
                        "company_name": "Corp B",
                        "location": "Austin, TX",
                        "description": "Tableau and SQL",
                        "detected_extensions": {"work_from_home": True, "posted_at": "1 day ago"},
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.Client, "get", fake_get)

    raw_json = jobs_api.search_serpapi_google_jobs.invoke(
        {"query": "Data Analyst", "location": "Austin, TX", "country": "us", "target_results": 20}
    )
    parsed = json.loads(raw_json)
    assert parsed["status"] == "ok"
    assert parsed["source"] == "serpapi_google_jobs"
    assert parsed["fetched_count"] == 2
    assert parsed["postings"][0]["salary_period"] == "hourly"
    assert parsed["postings"][1]["work_mode"] == "remote"
    assert calls["count"] == 3
    get_settings.cache_clear()
