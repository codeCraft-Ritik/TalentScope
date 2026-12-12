"""Deterministic market demand calculations, confidence scoring, and brief fallback."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from app.config import Settings, get_settings
from app.schemas.posting import BatchAnalysisOutput, JobPosting
from app.schemas.report import (
    ConfidenceTag,
    DateTrendPoint,
    DemandMetrics,
    EmployerCount,
    HiringOutlook,
    LLMBriefNarrative,
    MarketInsight,
    MarketRecommendation,
    RecencyBucket,
    SalaryMetrics,
    SkillStat,
)


def assign_confidence_tag(
    supporting_count: int,
    consistency: float = 1.0,
    settings: Settings | None = None,
) -> ConfidenceTag:
    """Deterministically assign HIGH / MEDIUM / LOW using explicit thresholds."""
    cfg = settings or get_settings()
    if supporting_count >= cfg.confidence_high_min_postings and consistency >= 0.7:
        return "HIGH"
    if supporting_count >= cfg.confidence_medium_min_postings:
        return "MEDIUM"
    return "LOW"


def compute_demand_metrics(
    postings: list[JobPosting],
    total_fetched: int,
    duplicates_removed: int,
    batch_outputs: list[BatchAnalysisOutput] | None = None,
) -> DemandMetrics:
    """Compute demand volume, recency distribution, employer concentration, and work modes."""
    total_relevant = len(postings)
    if total_relevant == 0:
        return DemandMetrics(
            total_fetched=total_fetched,
            duplicates_removed=duplicates_removed,
            total_relevant=0,
        )

    # Merge any LLM-detected work modes where regex marked 'unspecified'
    llm_work_mode: dict[str, str] = {}
    for batch in batch_outputs or []:
        for item in batch.postings:
            if item.detected_work_mode != "unspecified":
                llm_work_mode[item.job_id] = item.detected_work_mode

    employer_counter: Counter[str] = Counter()
    work_mode_counter: Counter[str] = Counter()
    date_counter: Counter[str] = Counter()
    recency_counts = {"Last 24h": 0, "2-7 days": 0, "8-14 days": 0, "15-30+ days": 0, "Unknown": 0}

    for p in postings:
        employer_name = (p.employer or "Undisclosed Employer").strip()
        employer_counter[employer_name] += 1

        wm = p.work_mode
        if wm == "unspecified" and p.job_id in llm_work_mode:
            wm = llm_work_mode[p.job_id]  # type: ignore[assignment]
        work_mode_counter[wm] += 1

        if p.posted_days_ago is None:
            recency_counts["Unknown"] += 1
        elif p.posted_days_ago <= 1:
            recency_counts["Last 24h"] += 1
        elif p.posted_days_ago <= 7:
            recency_counts["2-7 days"] += 1
        elif p.posted_days_ago <= 14:
            recency_counts["8-14 days"] += 1
        else:
            recency_counts["15-30+ days"] += 1

        if p.posted_at is not None:
            date_counter[p.posted_at.strftime("%Y-%m-%d")] += 1

    top_employers = [
        EmployerCount(
            employer=emp,
            posting_count=cnt,
            share_pct=round((cnt / total_relevant) * 100.0, 1),
        )
        for emp, cnt in employer_counter.most_common(10)
    ]

    top_3_total = sum(e.posting_count for e in top_employers[:3])
    top_3_concentration = round((top_3_total / total_relevant) * 100.0, 1)

    recency_buckets = [
        RecencyBucket(
            label=label,
            count=cnt,
            share_pct=round((cnt / total_relevant) * 100.0, 1),
        )
        for label, cnt in recency_counts.items()
        if cnt > 0
    ]

    daily_trend = [
        DateTrendPoint(date=day, count=cnt)
        for day, cnt in sorted(date_counter.items())
    ]

    return DemandMetrics(
        total_fetched=total_fetched,
        duplicates_removed=duplicates_removed,
        total_relevant=total_relevant,
        unique_employers=len(employer_counter),
        top_employers=top_employers,
        top_3_concentration_pct=top_3_concentration,
        recency_buckets=recency_buckets,
        daily_trend=daily_trend,
        work_mode_breakdown=dict(work_mode_counter),
    )


def determine_hiring_outlook(
    demand: DemandMetrics,
    salary: SalaryMetrics,
) -> HiringOutlook:
    """Deterministic fallback/baseline heuristic for hiring outlook."""
    if demand.total_relevant == 0:
        return HiringOutlook(
            label="Hard to fill",
            one_line_reason=(
                "Very limited active postings surfaced in this search; niche supply or narrow scope may extend time-to-hire."
            ),
        )

    fresh_count = sum(b.count for b in demand.recency_buckets if b.label in {"Last 24h", "2-7 days"})
    fresh_share = fresh_count / max(1, demand.total_relevant)

    if demand.unique_employers >= 20 and fresh_share >= 0.4:
        return HiringOutlook(
            label="Competitive",
            one_line_reason=(
                f"{demand.unique_employers} employers are actively competing across {demand.total_relevant} "
                "recent postings, so clear pay and strong ad positioning matter."
            ),
        )
    if demand.total_relevant < 12 or (salary.disclosure_rate_pct < 20 and demand.unique_employers < 8):
        return HiringOutlook(
            label="Hard to fill",
            one_line_reason=(
                f"Only {demand.total_relevant} relevant postings across {demand.unique_employers} employers "
                "indicate thinner market liquidity and potentially longer sourcing cycles."
            ),
        )
    if demand.top_3_concentration_pct > 55:
        return HiringOutlook(
            label="Favourable",
            one_line_reason=(
                f"Hiring is concentrated among a few employers ({demand.top_3_concentration_pct}% in top 3), "
                "giving well-positioned offers room to stand out."
            ),
        )
    return HiringOutlook(
        label="Competitive",
        one_line_reason=(
            f"Steady activity ({demand.total_relevant} postings across {demand.unique_employers} employers) "
            "means candidates have active choices."
        ),
    )


def build_deterministic_narrative(
    role: str,
    location: str,
    demand: DemandMetrics,
    salary: SalaryMetrics,
    skills: list[SkillStat],
    settings: Settings | None = None,
) -> LLMBriefNarrative:
    """Controlled fallback brief built strictly from computed numbers (never fabricated)."""
    cfg = settings or get_settings()
    total = demand.total_relevant

    if total == 0:
        return LLMBriefNarrative(
            summary=(
                f"No relevant job postings were found for {role} in {location} after exhausting "
                "search broadening retries. Market liquidity appears sparse or mismatched to the exact query."
            ),
            insights=[
                MarketInsight(
                    finding=f"Zero matching postings returned for {role} in {location}.",
                    confidence="LOW",
                    supporting_postings=0,
                    evidence="0 relevant postings remained after deduplication and broadening retries.",
                    caveat="Could reflect API query phrasing limits rather than true zero hiring.",
                ),
                MarketInsight(
                    finding="Compensation and skill benchmarks could not be established.",
                    confidence="LOW",
                    supporting_postings=0,
                    evidence="Insufficient sample size (0 postings).",
                    caveat="Broaden geographic scope or adjacent job titles before launching a campaign.",
                ),
            ],
            recommendations=MarketRecommendation(
                suggested_job_title=role,
                recommended_salary_band="Insufficient disclosed salary data — benchmark internally before publishing",
                top_skills_to_highlight=["Core domain skills", "Role-specific tooling"],
                reasoning="No verified postings were available to derive evidence-backed skill or pay bands.",
            ),
            hiring_outlook=determine_hiring_outlook(demand, salary),
        )

    top_skill_names = [s.skill for s in skills[:5]]
    top_emp = demand.top_employers[0] if demand.top_employers else None

    if salary.has_sufficient_data and salary.median_salary is not None and salary.middle_50_range is not None:
        pay_text = (
            f"Median disclosed annual pay is {salary.median_salary:,.0f} {salary.target_currency} "
            f"(middle 50%: {salary.middle_50_range[0]:,.0f}–{salary.middle_50_range[1]:,.0f} {salary.target_currency}) "
            f"across {salary.disclosed_count} postings ({salary.disclosure_rate_pct}% disclosure)."
        )
        rec_band = (
            f"{salary.middle_50_range[0]:,.0f} – {salary.middle_50_range[1]:,.0f} "
            f"{salary.target_currency} / year (median {salary.median_salary:,.0f})"
        )
    else:
        pay_text = (
            f"Only {salary.disclosed_count} of {total} postings ({salary.disclosure_rate_pct}%) disclosed usable salary data."
        )
        rec_band = f"Insufficient disclosed pay data in {salary.target_currency} (only {salary.disclosed_count} disclosed)"

    summary = (
        f"Analysis of {total} deduplicated {role} postings in {location} shows active hiring across "
        f"{demand.unique_employers} employers. {pay_text} "
        + (f"Top requested skills include {', '.join(top_skill_names[:3])}." if top_skill_names else "")
    ).strip()

    insights: list[MarketInsight] = [
        MarketInsight(
            finding=f"{total} relevant {role} postings active across {demand.unique_employers} employers.",
            confidence=assign_confidence_tag(total, settings=cfg),
            supporting_postings=total,
            evidence=(
                f"Collected sample of {total} deduplicated postings"
                + (f"; top employer is {top_emp.employer} ({top_emp.posting_count} postings)." if top_emp else ".")
            ),
            caveat="Represents collected API sample, not total addressable market volume.",
        ),
        MarketInsight(
            finding=pay_text,
            confidence=assign_confidence_tag(salary.disclosed_count, settings=cfg),
            supporting_postings=salary.disclosed_count,
            evidence=(
                f"{salary.disclosed_count} postings with verified employer-disclosed pay out of {total}."
            ),
            caveat="Non-disclosing postings may skew toward senior or negotiated compensation.",
        ),
    ]

    if skills:
        lead_skill = skills[0]
        insights.append(
            MarketInsight(
                finding=f"{lead_skill.skill} is the most requested capability ({lead_skill.percentage}% of postings).",
                confidence=assign_confidence_tag(lead_skill.posting_count, settings=cfg),
                supporting_postings=lead_skill.posting_count,
                evidence=(
                    f"Appears in {lead_skill.posting_count} of {total} postings; followed by "
                    + (", ".join(f"{s.skill} ({s.percentage}%)" for s in skills[1:4]) or "no secondary clusters")
                    + "."
                ),
                caveat="Extracted from job titles and descriptions; counted once per posting.",
            )
        )

    return LLMBriefNarrative(
        summary=summary,
        insights=insights,
        recommendations=MarketRecommendation(
            suggested_job_title=role,
            recommended_salary_band=rec_band,
            top_skills_to_highlight=top_skill_names or ["Domain expertise"],
            reasoning=(
                f"Lead with the top verified skills ({', '.join(top_skill_names[:3])}) "
                f"and anchor pay against the {salary.disclosed_count}-posting compensation sample."
                if top_skill_names
                else "Derived directly from collected posting volume and compensation disclosure."
            ),
        ),
        hiring_outlook=determine_hiring_outlook(demand, salary),
    )


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
