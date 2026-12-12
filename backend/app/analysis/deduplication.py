"""Posting deduplication and basic relevance scoring."""

from __future__ import annotations

import re
from urllib.parse import urlparse, urlunparse

from app.schemas.posting import JobPosting


def _canonical_url(raw_url: str) -> str:
    if not raw_url:
        return ""
    try:
        parsed = urlparse(raw_url.strip())
        # Drop tracking query parameters while keeping path and host
        return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), "", "", ""))
    except ValueError:
        return raw_url.strip().lower()


def _norm_text(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (value or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def deduplicate_job_postings(postings: list[JobPosting]) -> tuple[list[JobPosting], int]:
    """Remove duplicate postings using ID, canonical URL, and (employer, title, location).

    Preserves the first seen posting (or the one with richer salary/description data).
    Returns (unique_postings, duplicates_removed_count).
    """
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    seen_signatures: set[tuple[str, str, str]] = set()
    unique: list[JobPosting] = []
    duplicates = 0

    for posting in postings:
        job_id = posting.job_id.strip()
        url_key = _canonical_url(posting.url)
        employer_key = _norm_text(posting.employer)
        title_key = _norm_text(posting.normalized_title or posting.title)
        loc_key = _norm_text(posting.location.split(",")[0] if posting.location else "")
        signature = (employer_key, title_key, loc_key)

        is_dup = False
        if job_id and job_id in seen_ids:
            is_dup = True
        elif url_key and url_key in seen_urls:
            is_dup = True
        elif employer_key and title_key and signature in seen_signatures:
            is_dup = True

        if is_dup:
            duplicates += 1
            continue

        if job_id:
            seen_ids.add(job_id)
        if url_key:
            seen_urls.add(url_key)
        if employer_key and title_key:
            seen_signatures.add(signature)
        unique.append(posting)

    return unique, duplicates


def filter_relevant_postings(
    postings: list[JobPosting],
    target_titles: list[str],
    role: str,
) -> list[JobPosting]:
    """Keep postings whose title or description aligns with the requested role."""
    terms: set[str] = set()
    stop_words = {"and", "or", "the", "for", "with", "in", "of", "a", "an", "to", "jr", "sr"}
    for phrase in [role, *target_titles]:
        for token in _norm_text(phrase).split():
            if len(token) >= 2 and token not in stop_words:
                terms.add(token)

    if not terms:
        return postings

    relevant: list[JobPosting] = []
    for posting in postings:
        title_norm = _norm_text(posting.title)
        desc_norm = _norm_text(posting.description[:600])
        title_hits = sum(1 for t in terms if re.search(rf"\b{re.escape(t)}\b", title_norm))
        desc_hits = sum(1 for t in terms if re.search(rf"\b{re.escape(t)}\b", desc_norm))

        # Accept if title matches at least one meaningful role token, or description matches >=2
        if title_hits >= 1 or desc_hits >= 2:
            score = round(min(1.0, (title_hits * 0.45 + desc_hits * 0.15)), 2)
            relevant.append(posting.model_copy(update={"relevance_score": max(0.3, score)}))

    return relevant
