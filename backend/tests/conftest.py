"""Shared pytest fixtures for Talent Market Scout Agent tests.

All postings generated here are clearly labeled synthetic test fixtures for
deterministic unit and workflow testing when live API credentials are absent.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import pytest

from app.schemas.posting import JobPosting


def make_synthetic_posting(
    idx: int,
    title: str = "Data Analyst",
    employer: str = "Acme Analytics",
    location: str = "Bangalore",
    country: str = "IN",
    description: str = "Looking for SQL, Python, Postgres, Tableau, and Excel skills.",
    salary_min: float | None = 1200000.0,
    salary_max: float | None = 1800000.0,
    salary_currency: str = "INR",
    salary_period: str = "annual",
    salary_is_predicted: bool = False,
    days_ago: int = 3,
    work_mode: str = "hybrid",
) -> JobPosting:
    now = datetime.now(timezone.utc)
    return JobPosting(
        job_id=f"syn-{idx}",
        title=title,
        normalized_title=title.lower(),
        employer=employer,
        location=location,
        country=country,
        description=description,
        url=f"https://example.test/jobs/{idx}",
        posted_at=now - timedelta(days=days_ago),
        posted_days_ago=days_ago,
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=salary_currency,
        salary_period=salary_period,  # type: ignore[arg-type]
        salary_is_predicted=salary_is_predicted,
        employment_type="permanent / full_time",
        work_mode=work_mode,  # type: ignore[arg-type]
        source="synthetic_fixture",
    )


@pytest.fixture
def large_posting_batch() -> list[dict]:
    """Generate 225 distinct postings (>200) to verify Send() parallel batching."""
    employers = ["Flipkart", "Swiggy", "Razorpay", "Atlassian", "PhonePe", "Meesho", "Uber", "Zomato"]
    descriptions = [
        "Requires SQL, Postgres, Python, Tableau, and Power BI for product analytics.",
        "Strong PostgreSQL, Python, Excel, Snowflake, and dbt experience.",
        "React.js, TypeScript, SQL, and A/B testing with Looker.",
        "Python, Pandas, Apache Airflow, AWS, and PostgreSQL.",
    ]
    items = []
    for i in range(1, 226):
        has_sal = i % 2 == 0
        p = make_synthetic_posting(
            idx=i,
            title=f"Senior Data Analyst ({i % 15})" if i % 4 == 0 else f"Data Analyst - Track {i % 15}",
            employer=f"{employers[i % len(employers)]} Unit {(i // len(employers)) + 1}",
            location="Bangalore, Karnataka",
            description=descriptions[i % len(descriptions)],
            salary_min=1000000.0 + (i % 10) * 100000 if has_sal else None,
            salary_max=1500000.0 + (i % 10) * 120000 if has_sal else None,
            days_ago=i % 25,
        )
        items.append(p.model_dump(mode="json"))
    return items
