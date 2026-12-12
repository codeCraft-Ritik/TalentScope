"""Real jobs API integrations exposed as LangChain @tool functions.

Primary source: Adzuna Jobs API (https://developer.adzuna.com/).
Fallback source: Remotive public jobs API (https://remotive.com/api/remote-jobs)
for remote-friendly tech roles when Adzuna is unavailable or unconfigured.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from langchain_core.tools import tool
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import get_settings
from app.schemas.posting import JobPosting

logger = logging.getLogger(__name__)

# Adzuna supports a specific set of country endpoints.
ADZUNA_COUNTRY_ALIASES: dict[str, str] = {
    "india": "in",
    "bangalore": "in",
    "bengaluru": "in",
    "hyderabad": "in",
    "mumbai": "in",
    "delhi": "in",
    "pune": "in",
    "chennai": "in",
    "gurgaon": "in",
    "noida": "in",
    "in": "in",
    "usa": "us",
    "united states": "us",
    "us": "us",
    "texas": "us",
    "austin": "us",
    "dallas": "us",
    "houston": "us",
    "new york": "us",
    "san francisco": "us",
    "california": "us",
    "seattle": "us",
    "chicago": "us",
    "boston": "us",
    "uk": "gb",
    "united kingdom": "gb",
    "england": "gb",
    "london": "gb",
    "manchester": "gb",
    "gb": "gb",
    "canada": "ca",
    "toronto": "ca",
    "vancouver": "ca",
    "ca": "ca",
    "australia": "au",
    "sydney": "au",
    "melbourne": "au",
    "au": "au",
    "germany": "de",
    "berlin": "de",
    "munich": "de",
    "de": "de",
    "france": "fr",
    "paris": "fr",
    "fr": "fr",
    "singapore": "sg",
    "sg": "sg",
    "netherlands": "nl",
    "amsterdam": "nl",
    "nl": "nl",
}

COUNTRY_DEFAULT_CURRENCY: dict[str, str] = {
    "in": "INR",
    "us": "USD",
    "gb": "GBP",
    "ca": "CAD",
    "au": "AUD",
    "de": "EUR",
    "fr": "EUR",
    "nl": "EUR",
    "sg": "SGD",
}


class JobsAPIError(RuntimeError):
    """Raised on upstream jobs API authentication, rate limit, or transport failures."""


class RetryableHTTPError(JobsAPIError):
    """Transient HTTP error eligible for exponential backoff retry."""


def infer_country_code(location: str, default: str = "us") -> str:
    """Infer the Adzuna 2-letter country code from a free-text location."""
    lowered = (location or "").strip().lower()
    if not lowered:
        return default
    for token in re.split(r"[,;/\s]+", lowered):
        if token in ADZUNA_COUNTRY_ALIASES:
            return ADZUNA_COUNTRY_ALIASES[token]
    for phrase, code in ADZUNA_COUNTRY_ALIASES.items():
        if phrase in lowered:
            return code
    return default


def _parse_posted_datetime(raw_date: str | None) -> tuple[datetime | None, int | None]:
    if not raw_date:
        return None, None
    try:
        cleaned = raw_date.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        days_ago = max(0, (datetime.now(timezone.utc) - dt).days)
        return dt, days_ago
    except ValueError:
        return None, None


def _detect_work_mode(title: str, description: str, location: str) -> str:
    text = f"{title} {description} {location}".lower()
    if re.search(r"\bhybrid\b", text):
        return "hybrid"
    if re.search(r"\b(remote|work from home|wfh|telecommute)\b", text):
        return "remote"
    if re.search(r"\b(on-site|onsite|in-office|in office)\b", text):
        return "onsite"
    return "unspecified"


def _normalize_title_text(title: str) -> str:
    cleaned = re.sub(r"\s+", " ", (title or "").strip().lower())
    cleaned = re.sub(r"[^a-z0-9+#.\s/-]", "", cleaned)
    return cleaned


def _infer_salary_period(
    sal_min: float | None,
    sal_max: float | None,
    description: str,
    country_code: str,
) -> str:
    values = [v for v in (sal_min, sal_max) if v is not None and v > 0]
    if not values:
        return "unknown"
    avg_val = sum(values) / len(values)
    desc_lower = (description or "").lower()

    if re.search(r"\b(per hour|an hour|/hr|/hour|hourly)\b", desc_lower) or avg_val < 250:
        return "hourly"
    if re.search(r"\b(per day|a day|/day|daily)\b", desc_lower) or (250 <= avg_val < 1800):
        return "daily"
    if re.search(r"\b(per month|a month|/month|/mo|monthly)\b", desc_lower):
        return "monthly"
    # Adzuna India sometimes reports monthly salaries between 10,000 and 120,000 INR if below typical annual CTC
    if country_code == "in" and avg_val < 120_000:
        return "monthly"
    return "annual"


def normalize_adzuna_posting(raw: dict[str, Any], country_code: str) -> JobPosting | None:
    """Convert a single Adzuna result object into a validated JobPosting."""
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()
    if not title:
        return None

    job_id = str(raw.get("id") or "").strip()
    url = str(raw.get("redirect_url") or raw.get("adref") or "").strip()
    if not job_id:
        job_id = f"adzuna-{abs(hash((title, url)))}"

    company_obj = raw.get("company") if isinstance(raw.get("company"), dict) else {}
    employer = str(company_obj.get("display_name") or "Undisclosed Employer").strip()

    location_obj = raw.get("location") if isinstance(raw.get("location"), dict) else {}
    loc_name = str(location_obj.get("display_name") or "").strip()

    description = str(raw.get("description") or "").strip()
    posted_dt, days_ago = _parse_posted_datetime(raw.get("created"))

    def _safe_float(val: Any) -> float | None:
        if val is None or val == "":
            return None
        try:
            num = float(val)
            return num if num > 0 else None
        except (TypeError, ValueError):
            return None

    sal_min = _safe_float(raw.get("salary_min"))
    sal_max = _safe_float(raw.get("salary_max"))
    is_predicted = str(raw.get("salary_is_predicted") or "0") == "1"
    period = _infer_salary_period(sal_min, sal_max, description, country_code)

    category_obj = raw.get("category") if isinstance(raw.get("category"), dict) else {}
    contract_time = str(raw.get("contract_time") or "").replace("_", " ").strip()
    contract_type = str(raw.get("contract_type") or "").replace("_", " ").strip()
    employment_type = " / ".join(p for p in (contract_type, contract_time) if p)

    return JobPosting(
        job_id=job_id,
        title=title,
        normalized_title=_normalize_title_text(title),
        employer=employer,
        location=loc_name,
        country=country_code.upper(),
        description=description,
        url=url,
        posted_at=posted_dt,
        posted_days_ago=days_ago,
        salary_min=sal_min,
        salary_max=sal_max,
        salary_currency=COUNTRY_DEFAULT_CURRENCY.get(country_code.lower(), "USD"),
        salary_period=period,  # type: ignore[arg-type]
        salary_is_predicted=is_predicted,
        employment_type=employment_type,
        work_mode=_detect_work_mode(title, description, loc_name),  # type: ignore[arg-type]
        source="adzuna",
        raw_category=str(category_obj.get("label") or ""),
    )


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.8, min=0.8, max=4.0),
    retry=retry_if_exception_type(RetryableHTTPError),
)
def _request_adzuna_page(
    country: str,
    page: int,
    params: dict[str, Any],
    timeout_seconds: float,
    base_url: str,
) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/{country.lower()}/search/{page}"
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.get(url, params=params)
    except httpx.TimeoutException as exc:
        raise RetryableHTTPError(f"Adzuna API timed out on page {page}.") from exc
    except httpx.RequestError as exc:
        raise RetryableHTTPError(f"Network error contacting Adzuna API: {exc}") from exc

    if resp.status_code in (401, 403):
        raise JobsAPIError("Adzuna API authentication failed. Verify ADZUNA_APP_ID and ADZUNA_APP_KEY.")
    if resp.status_code == 429:
        raise RetryableHTTPError("Adzuna API rate limit hit (HTTP 429).")
    if resp.status_code >= 500:
        raise RetryableHTTPError(f"Adzuna API server error (HTTP {resp.status_code}).")
    if resp.status_code >= 400:
        raise JobsAPIError(f"Adzuna API returned HTTP {resp.status_code}: {resp.text[:200]}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise JobsAPIError("Adzuna API returned malformed JSON.") from exc

    if not isinstance(data, dict) or "results" not in data:
        raise JobsAPIError("Adzuna API response missing expected 'results' key.")
    return data


def fetch_adzuna_postings_direct(
    query: str,
    location: str = "",
    country: str = "us",
    max_days_old: int = 30,
    target_results: int = 50,
    remote_only: bool = False,
) -> tuple[list[JobPosting], int, list[str]]:
    """Fetch and normalize postings directly from Adzuna across pages.

    Returns (postings, reported_total_count, warnings).
    """
    settings = get_settings()
    if not settings.has_adzuna_credentials:
        raise JobsAPIError("Adzuna credentials are not configured (ADZUNA_APP_ID / ADZUNA_APP_KEY).")

    country_code = (country or infer_country_code(location, settings.adzuna_default_country)).lower()
    per_page = min(50, max(10, target_results))
    pages_needed = max(1, (target_results + per_page - 1) // per_page)
    pages_needed = min(pages_needed, 6)  # Cap at 300 postings per query to respect free-tier quotas

    collected: list[JobPosting] = []
    warnings: list[str] = []
    reported_total = 0

    what_query = f"{query} remote".strip() if remote_only and "remote" not in query.lower() else query

    for page in range(1, pages_needed + 1):
        params: dict[str, Any] = {
            "app_id": settings.adzuna_app_id,
            "app_key": settings.adzuna_app_key,
            "what": what_query,
            "results_per_page": per_page,
            "max_days_old": max(1, min(90, max_days_old)),
            "content-type": "application/json",
        }
        if location.strip():
            # Avoid passing the country name itself as `where` if it matches country_code
            loc_clean = location.strip()
            if loc_clean.lower() not in {"usa", "us", "uk", "india", "canada", "australia"}:
                params["where"] = loc_clean

        payload = _request_adzuna_page(
            country=country_code,
            page=page,
            params=params,
            timeout_seconds=settings.adzuna_timeout_seconds,
            base_url=settings.adzuna_base_url,
        )
        if page == 1:
            reported_total = int(payload.get("count") or 0)

        results = payload.get("results") or []
        if not isinstance(results, list) or not results:
            break

        for raw_item in results:
            normalized = normalize_adzuna_posting(raw_item, country_code=country_code)
            if normalized is not None:
                collected.append(normalized)

        if len(results) < per_page or len(collected) >= target_results:
            break

    return collected[:target_results], reported_total, warnings


@tool
def search_adzuna_jobs(
    query: str,
    location: str = "",
    country: str = "us",
    max_days_old: int = 30,
    target_results: int = 50,
    remote_only: bool = False,
) -> str:
    """Search the Adzuna Jobs API for real job postings matching a role and location.

    Use this tool to gather live job market postings, employer names, salary ranges,
    posting dates, and job descriptions.

    Args:
        query: Job title or search keywords (e.g. "Data Analyst" or "Software Engineer").
        location: City or state/region (e.g. "Bangalore" or "Austin, Texas").
        country: Two-letter Adzuna country code ("us", "in", "gb", "ca", "au", "de", etc.).
        max_days_old: Maximum posting age in days (1-90).
        target_results: Target number of postings to fetch for this query (10-300).
        remote_only: Whether to prioritize remote roles in the query.
    """
    try:
        postings, total_available, warnings = fetch_adzuna_postings_direct(
            query=query,
            location=location,
            country=country,
            max_days_old=max_days_old,
            target_results=target_results,
            remote_only=remote_only,
        )
        return json.dumps(
            {
                "status": "ok",
                "source": "adzuna",
                "query": query,
                "location": location,
                "country": country,
                "reported_total_available": total_available,
                "fetched_count": len(postings),
                "warnings": warnings,
                "postings": [p.model_dump(mode="json") for p in postings],
            }
        )
    except JobsAPIError as exc:
        return json.dumps({"status": "error", "source": "adzuna", "error": str(exc), "postings": []})


@tool
def search_remotive_jobs(query: str, limit: int = 50) -> str:
    """Fallback public remote-jobs search via Remotive API when Adzuna is unavailable.

    Limitation: Remotive only lists remote-friendly roles and rarely includes granular
    city-level or Indian local salary bands.
    """
    settings = get_settings()
    if not settings.enable_public_fallback_api:
        return json.dumps(
            {"status": "disabled", "source": "remotive", "error": "Public fallback disabled.", "postings": []}
        )

    try:
        with httpx.Client(timeout=settings.adzuna_timeout_seconds) as client:
            resp = client.get("https://remotive.com/api/remote-jobs", params={"search": query, "limit": limit})
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        return json.dumps({"status": "error", "source": "remotive", "error": str(exc), "postings": []})

    raw_jobs = data.get("jobs") if isinstance(data, dict) else []
    postings: list[dict[str, Any]] = []
    for item in (raw_jobs or [])[:limit]:
        if not isinstance(item, dict) or not item.get("title"):
            continue
        posted_dt, days_ago = _parse_posted_datetime(item.get("publication_date"))
        postings.append(
            JobPosting(
                job_id=f"remotive-{item.get('id', '')}",
                title=str(item.get("title", "")).strip(),
                normalized_title=_normalize_title_text(str(item.get("title", ""))),
                employer=str(item.get("company_name") or "Undisclosed Employer").strip(),
                location=str(item.get("candidate_required_location") or "Remote").strip(),
                country="REMOTE",
                description=re.sub(r"<[^>]+>", " ", str(item.get("description") or ""))[:2000],
                url=str(item.get("url") or ""),
                posted_at=posted_dt,
                posted_days_ago=days_ago,
                employment_type=str(item.get("job_type") or ""),
                work_mode="remote",
                source="remotive",
                raw_category=str(item.get("category") or ""),
            ).model_dump(mode="json")
        )

    return json.dumps(
        {
            "status": "ok",
            "source": "remotive",
            "query": query,
            "fetched_count": len(postings),
            "warnings": ["Fallback Remotive API used (remote-only listings; location/salary coverage is limited)."],
            "postings": postings,
        }
    )


def _parse_relative_posted_at(raw_posted: str | None) -> tuple[datetime | None, int | None]:
    """Convert Google Jobs relative strings like '3 days ago' or '12 hours ago' to UTC datetime."""
    if not raw_posted:
        return None, None
    text = raw_posted.strip().lower()
    now = datetime.now(timezone.utc)
    if "today" in text or "just posted" in text or "hour" in text or "minute" in text:
        return now, 0
    match = re.search(r"(\d+)\s+(day|week|month|year)", text)
    if not match:
        return None, None
    num = int(match.group(1))
    unit = match.group(2)
    if unit == "day":
        days = num
    elif unit == "week":
        days = num * 7
    elif unit == "month":
        days = num * 30
    else:
        days = num * 365
    return now - timedelta(days=days), days


def _parse_serpapi_salary(
    raw_salary: str | None,
    default_currency: str,
) -> tuple[float | None, float | None, str, str]:
    """Parse Google Jobs salary strings such as '$110K-$140K a year' or '₹8L-₹14L a year'."""
    if not raw_salary:
        return None, None, default_currency, "unknown"
    text = raw_salary.strip()
    lower = text.lower()

    currency = default_currency
    if "₹" in text or "inr" in lower or "rs" in lower or re.search(r"\d\s*l(?:akh)?\b", lower):
        currency = "INR"
    elif "£" in text or "gbp" in lower:
        currency = "GBP"
    elif "€" in text or "eur" in lower:
        currency = "EUR"
    elif "c$" in lower or "cad" in lower:
        currency = "CAD"
    elif "a$" in lower or "aud" in lower:
        currency = "AUD"
    elif "$" in text or "usd" in lower:
        currency = "USD"

    period = "unknown"
    if any(tok in lower for tok in ("hour", "/hr", "hr")):
        period = "hourly"
    elif any(tok in lower for tok in ("day", "/day")):
        period = "daily"
    elif any(tok in lower for tok in ("month", "/mo")):
        period = "monthly"
    elif any(tok in lower for tok in ("year", "annum", "/yr", "yr")):
        period = "annual"

    # Extract numeric tokens with optional K / M / L (Lakh) suffix
    tokens = re.findall(r"(\d+(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s*([kKmMlL])?", text)
    values: list[float] = []
    for num_str, suffix in tokens:
        try:
            val = float(num_str.replace(",", ""))
        except ValueError:
            continue
        suf = suffix.lower()
        if suf == "k":
            val *= 1_000.0
        elif suf == "m":
            val *= 1_000_000.0
        elif suf == "l":
            val *= 100_000.0
        if val > 0:
            values.append(val)

    if not values:
        return None, None, currency, "unknown"

    sal_min = values[0]
    sal_max = values[1] if len(values) > 1 else values[0]
    if sal_min > sal_max:
        sal_min, sal_max = sal_max, sal_min

    if period == "unknown":
        avg_val = (sal_min + sal_max) / 2.0
        if avg_val < 250:
            period = "hourly"
        elif currency == "INR" and avg_val < 120_000:
            period = "monthly"
        else:
            period = "annual"

    return sal_min, sal_max, currency, period


def normalize_serpapi_posting(raw: dict[str, Any], country_code: str) -> JobPosting | None:
    """Convert a single SerpApi Google Jobs `jobs_results` entry into a JobPosting."""
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()
    if not title:
        return None

    employer = str(raw.get("company_name") or "Undisclosed Employer").strip()
    loc_name = str(raw.get("location") or "").strip()
    description = str(raw.get("description") or "").strip()

    ext = raw.get("detected_extensions") if isinstance(raw.get("detected_extensions"), dict) else {}
    extensions_list = raw.get("extensions") if isinstance(raw.get("extensions"), list) else []

    posted_raw = ext.get("posted_at") or next(
        (str(e) for e in extensions_list if "ago" in str(e).lower() or "today" in str(e).lower()),
        None,
    )
    posted_dt, days_ago = _parse_relative_posted_at(posted_raw)

    salary_raw = ext.get("salary") or next(
        (
            str(e)
            for e in extensions_list
            if any(sym in str(e) for sym in ("$", "₹", "£", "€"))
            and any(unit in str(e).lower() for unit in ("year", "month", "hour", "day", "k", "l"))
        ),
        None,
    )
    default_curr = COUNTRY_DEFAULT_CURRENCY.get(country_code.lower(), "USD")
    sal_min, sal_max, sal_curr, sal_period = _parse_serpapi_salary(salary_raw, default_curr)

    work_mode = _detect_work_mode(title, description, loc_name)
    if ext.get("work_from_home") is True or any("work from home" in str(e).lower() for e in extensions_list):
        if work_mode == "unspecified":
            work_mode = "remote"

    apply_options = raw.get("apply_options") if isinstance(raw.get("apply_options"), list) else []
    url = ""
    if apply_options and isinstance(apply_options[0], dict):
        url = str(apply_options[0].get("link") or "").strip()
    if not url:
        url = str(raw.get("share_link") or "").strip()

    job_id = str(raw.get("job_id") or "").strip() or f"serpapi-{abs(hash((title, employer, url)))}"
    via = str(raw.get("via") or "").replace("via ", "").strip()
    source_label = f"google_jobs ({via})" if via else "google_jobs"

    return JobPosting(
        job_id=job_id,
        title=title,
        normalized_title=_normalize_title_text(title),
        employer=employer,
        location=loc_name,
        country=country_code.upper(),
        description=description,
        url=url,
        posted_at=posted_dt,
        posted_days_ago=days_ago,
        salary_min=sal_min,
        salary_max=sal_max,
        salary_currency=sal_curr,
        salary_period=sal_period,  # type: ignore[arg-type]
        salary_is_predicted=False,
        employment_type=str(ext.get("schedule_type") or ""),
        work_mode=work_mode,  # type: ignore[arg-type]
        source=source_label,
        raw_category="",
    )


@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=0.8, min=0.8, max=4.0),
    retry=retry_if_exception_type(RetryableHTTPError),
)
def _request_serpapi_page(
    params: dict[str, Any],
    timeout_seconds: float,
    base_url: str,
) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.get(base_url, params=params)
    except httpx.TimeoutException as exc:
        raise RetryableHTTPError("SerpApi Google Jobs request timed out.") from exc
    except httpx.RequestError as exc:
        raise RetryableHTTPError(f"Network error contacting SerpApi: {exc}") from exc

    if resp.status_code in (401, 403):
        raise JobsAPIError("SerpApi authentication failed. Verify SERPAPI_API_KEY.")
    if resp.status_code == 429:
        raise RetryableHTTPError("SerpApi rate limit hit (HTTP 429).")
    if resp.status_code >= 500:
        raise RetryableHTTPError(f"SerpApi server error (HTTP {resp.status_code}).")
    if resp.status_code >= 400:
        raise JobsAPIError(f"SerpApi returned HTTP {resp.status_code}: {resp.text[:200]}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise JobsAPIError("SerpApi returned malformed JSON.") from exc

    if not isinstance(data, dict):
        raise JobsAPIError("SerpApi response is not a JSON object.")
    if data.get("error"):
        err_msg = str(data["error"])
        if "invalid api key" in err_msg.lower():
            raise JobsAPIError(f"SerpApi authentication failed: {err_msg}")
        raise JobsAPIError(f"SerpApi error: {err_msg}")
    return data


def fetch_serpapi_postings_direct(
    query: str,
    location: str = "",
    country: str = "us",
    max_days_old: int = 30,
    target_results: int = 30,
    remote_only: bool = False,
) -> tuple[list[JobPosting], list[str]]:
    """Fetch and normalize Google Jobs postings via SerpApi with next_page_token pagination."""
    settings = get_settings()
    if not settings.has_serpapi_credentials:
        raise JobsAPIError("SERPAPI_API_KEY is not configured.")

    country_code = (country or infer_country_code(location, settings.adzuna_default_country)).lower()
    q_text = f"{query} remote".strip() if remote_only and "remote" not in query.lower() else query
    if location.strip() and location.strip().lower() not in q_text.lower():
        q_text = f"{q_text} in {location.strip()}"

    chips = "date_posted:month"
    if max_days_old <= 1:
        chips = "date_posted:today"
    elif max_days_old <= 3:
        chips = "date_posted:3days"
    elif max_days_old <= 7:
        chips = "date_posted:week"

    collected: list[JobPosting] = []
    warnings: list[str] = []
    next_token: str | None = None
    max_pages = max(1, min(6, (target_results + 9) // 10))

    for _ in range(max_pages):
        params: dict[str, Any] = {
            "engine": "google_jobs",
            "q": q_text,
            "gl": country_code,
            "hl": "en",
            "chips": chips,
            "api_key": settings.serpapi_api_key,
        }
        if location.strip():
            params["location"] = location.strip()
        if next_token:
            params["next_page_token"] = next_token

        payload = _request_serpapi_page(
            params=params,
            timeout_seconds=settings.serpapi_timeout_seconds,
            base_url=settings.serpapi_base_url,
        )
        results = payload.get("jobs_results") or []
        if not isinstance(results, list) or not results:
            break

        for raw_item in results:
            normalized = normalize_serpapi_posting(raw_item, country_code=country_code)
            if normalized is not None:
                collected.append(normalized)

        pagination = payload.get("serpapi_pagination") or {}
        next_token = pagination.get("next_page_token") if isinstance(pagination, dict) else None
        if not next_token or len(collected) >= target_results:
            break

    return collected[:target_results], warnings


@tool
def search_serpapi_google_jobs(
    query: str,
    location: str = "",
    country: str = "us",
    max_days_old: int = 30,
    target_results: int = 30,
    remote_only: bool = False,
) -> str:
    """Search Google Jobs via SerpApi (https://serpapi.com/search?engine=google_jobs).

    Use this tool to collect live job postings aggregated from Google Jobs, including
    employer names, posting recency, salary snippets when disclosed, descriptions, and apply links.

    Args:
        query: Job title or search keywords (e.g. "Data Analyst" or "Software Engineer").
        location: City, state, or region (e.g. "Bangalore, India" or "Austin, Texas").
        country: Two-letter Google country code ("in", "us", "gb", "ca", "au", etc.).
        max_days_old: Posting age filter in days (1-90).
        target_results: Target number of postings to fetch for this query.
        remote_only: Whether to prioritize remote roles.
    """
    try:
        postings, warnings = fetch_serpapi_postings_direct(
            query=query,
            location=location,
            country=country,
            max_days_old=max_days_old,
            target_results=target_results,
            remote_only=remote_only,
        )
        return json.dumps(
            {
                "status": "ok",
                "source": "serpapi_google_jobs",
                "query": query,
                "location": location,
                "country": country,
                "fetched_count": len(postings),
                "warnings": warnings,
                "postings": [p.model_dump(mode="json") for p in postings],
            }
        )
    except JobsAPIError as exc:
        return json.dumps({"status": "error", "source": "serpapi_google_jobs", "error": str(exc), "postings": []})


ALL_JOBS_TOOLS = [search_serpapi_google_jobs, search_adzuna_jobs, search_remotive_jobs]
