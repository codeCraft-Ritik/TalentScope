"""Unit tests for deduplication, compensation normalization, skill aggregation, and metrics."""

from __future__ import annotations

from app.analysis.compensation import compute_salary_metrics
from app.analysis.deduplication import deduplicate_job_postings, filter_relevant_postings
from app.analysis.markdown import render_market_brief_markdown
from app.analysis.metrics import assign_confidence_tag, build_deterministic_narrative, compute_demand_metrics
from app.analysis.skills import aggregate_skills, normalize_skill_name
from app.schemas.report import MarketBrief, RunNotes
from tests.conftest import make_synthetic_posting


def test_deduplication_by_id_url_and_signature():
    p1 = make_synthetic_posting(1, title="Data Analyst", employer="Acme Corp", location="Bangalore")
    p_dup_id = p1.model_copy()
    p_dup_url = make_synthetic_posting(2, title="Data Analyst", employer="Other Name", location="Bangalore")
    p_dup_url = p_dup_url.model_copy(update={"url": "https://example.test/jobs/1?utm_source=test"})
    p_dup_sig = make_synthetic_posting(3, title="Data Analyst!", employer="Acme Corp", location="Bangalore, IN")
    p_unique = make_synthetic_posting(4, title="BI Analyst", employer="Beta Corp", location="Bangalore")

    unique, removed = deduplicate_job_postings([p1, p_dup_id, p_dup_url, p_dup_sig, p_unique])
    assert len(unique) == 2
    assert removed == 3


def test_relevance_filtering():
    p_good = make_synthetic_posting(1, title="Senior Data Analyst")
    p_bad = make_synthetic_posting(2, title="Warehouse Forklift Operator", description="Forklift logistics.")
    filtered = filter_relevant_postings([p_good, p_bad], target_titles=["Data Analyst"], role="Data Analyst")
    assert len(filtered) == 1
    assert filtered[0].job_id == "syn-1"


def test_compensation_normalizes_hourly_monthly_and_currencies():
    postings = [
        # $50/hr -> $104,000/yr
        make_synthetic_posting(1, salary_min=50.0, salary_max=50.0, salary_currency="USD", salary_period="hourly"),
        # $10,000/mo -> $120,000/yr
        make_synthetic_posting(2, salary_min=10000.0, salary_max=10000.0, salary_currency="USD", salary_period="monthly"),
        # $140,000/yr
        make_synthetic_posting(3, salary_min=140000.0, salary_max=140000.0, salary_currency="USD", salary_period="annual"),
        # Predicted salary excluded by default
        make_synthetic_posting(
            4, salary_min=200000.0, salary_max=200000.0, salary_currency="USD", salary_period="annual", salary_is_predicted=True
        ),
        # Missing salary
        make_synthetic_posting(5, salary_min=None, salary_max=None, salary_period="unknown"),
    ]
    metrics = compute_salary_metrics(postings, target_currency="USD")
    assert metrics.disclosed_count == 3
    assert metrics.predicted_excluded_count == 1
    assert metrics.disclosure_rate_pct == 60.0
    assert metrics.min_salary == 104000.0
    assert metrics.median_salary == 120000.0
    assert metrics.max_salary == 140000.0
    assert metrics.has_sufficient_data is True


def test_compensation_missing_all_salaries():
    postings = [make_synthetic_posting(i, salary_min=None, salary_max=None, salary_period="unknown") for i in range(4)]
    metrics = compute_salary_metrics(postings, target_currency="INR")
    assert metrics.disclosed_count == 0
    assert metrics.has_sufficient_data is False
    assert metrics.median_salary is None


def test_skill_normalization_and_once_per_posting():
    assert normalize_skill_name("Postgres") == "PostgreSQL"
    assert normalize_skill_name("React.js") == "React"
    assert normalize_skill_name("NodeJS") == "Node.js"
    assert normalize_skill_name("Java") != normalize_skill_name("JavaScript")

    # Postgres + PostgreSQL + SQL repeated in the same posting must only count once each!
    p1 = make_synthetic_posting(
        1,
        description="Postgres, PostgreSQL, psql, SQL, SQL, React.js, ReactJS, and Java Spring Boot.",
    )
    p2 = make_synthetic_posting(
        2,
        description="Python and SQL with Node.js and NodeJS.",
    )
    stats = aggregate_skills([p1, p2])
    counts = {s.skill: s.posting_count for s in stats}
    assert counts["PostgreSQL"] == 1
    assert counts["SQL"] == 2
    assert counts["React"] == 1
    assert counts["Node.js"] == 1
    assert counts["Java"] == 1
    assert "JavaScript" not in counts

    # Conversely, JavaScript alone must not increment Java
    p3 = make_synthetic_posting(3, description="Frontend role requiring JavaScript and TypeScript.")
    js_counts = {s.skill: s.posting_count for s in aggregate_skills([p3])}
    assert js_counts.get("JavaScript") == 1
    assert "Java" not in js_counts


def test_confidence_thresholds_and_markdown():
    assert assign_confidence_tag(30) == "HIGH"
    assert assign_confidence_tag(12) == "MEDIUM"
    assert assign_confidence_tag(3) == "LOW"

    postings = [make_synthetic_posting(i) for i in range(12)]
    demand = compute_demand_metrics(postings, total_fetched=15, duplicates_removed=3)
    salary = compute_salary_metrics(postings, target_currency="INR")
    skills = aggregate_skills(postings)
    narrative = build_deterministic_narrative("Data Analyst", "Bangalore", demand, salary, skills)

    brief = MarketBrief(
        thread_id="t-1",
        generated_at="2026-12-12T00:00:00Z",
        role="Data Analyst",
        location="Bangalore",
        summary=narrative.summary,
        insights=narrative.insights,
        recommendations=narrative.recommendations,
        hiring_outlook=narrative.hiring_outlook,
        demand_metrics=demand,
        salary_metrics=salary,
        top_skills=skills,
        run_notes=RunNotes(original_request="Data Analyst in Bangalore", relevant_postings_analysed=12),
    )
    md = render_market_brief_markdown(brief)
    assert "# Talent Market Brief: Data Analyst — Bangalore" in md
    assert brief.hiring_outlook.label in {"Favourable", "Competitive", "Hard to fill"}
