"""Render a validated MarketBrief into clean, client-ready Markdown."""

from __future__ import annotations

from app.schemas.report import MarketBrief


def render_market_brief_markdown(brief: MarketBrief) -> str:
    """Convert a MarketBrief model into structured Markdown for CSMs and exports."""
    lines: list[str] = []
    lines.append(f"# Talent Market Brief: {brief.role} — {brief.location}")
    lines.append("")
    lines.append(f"**Thread ID:** `{brief.thread_id}`  ")
    lines.append(f"**Generated:** {brief.generated_at}  ")
    lines.append(f"**Hiring Outlook:** **{brief.hiring_outlook.label}** — {brief.hiring_outlook.one_line_reason}")
    lines.append("")

    lines.append("## Executive Summary")
    lines.append(brief.summary)
    lines.append("")

    lines.append("## Key Market Metrics")
    dm = brief.demand_metrics
    sm = brief.salary_metrics
    lines.append(f"- **Relevant Postings Analysed:** {dm.total_relevant} (fetched {dm.total_fetched}, removed {dm.duplicates_removed} duplicates)")
    lines.append(f"- **Unique Hiring Employers:** {dm.unique_employers} (Top-3 concentration: {dm.top_3_concentration_pct}%)")
    if sm.has_sufficient_data and sm.median_salary is not None and sm.middle_50_range is not None:
        lines.append(
            f"- **Annual Salary ({sm.target_currency}):** Median **{sm.median_salary:,.0f}** | "
            f"Middle 50%: **{sm.middle_50_range[0]:,.0f} – {sm.middle_50_range[1]:,.0f}** | "
            f"Full Range: {sm.min_salary:,.0f} – {sm.max_salary:,.0f}"
        )
    else:
        lines.append(f"- **Annual Salary ({sm.target_currency}):** Insufficient disclosed pay data ({sm.disclosed_count} postings)")
    lines.append(f"- **Salary Disclosure Rate:** {sm.disclosure_rate_pct}% ({sm.disclosed_count} of {dm.total_relevant} postings)")
    lines.append("")

    lines.append("## Evidence-Backed Insights")
    for idx, ins in enumerate(brief.insights, start=1):
        lines.append(
            f"{idx}. **[{ins.confidence} | {ins.supporting_postings} postings]** {ins.finding}"
        )
        lines.append(f"   - *Evidence:* {ins.evidence}")
        if ins.caveat:
            lines.append(f"   - *Caveat:* {ins.caveat}")
    lines.append("")

    lines.append("## Recommendations")
    rec = brief.recommendations
    lines.append(f"- **Suggested Job Title:** {rec.suggested_job_title}")
    lines.append(f"- **Recommended Salary Band:** {rec.recommended_salary_band}")
    lines.append(f"- **Top Skills to Lead With:** {', '.join(rec.top_skills_to_highlight)}")
    lines.append(f"- **Reasoning:** {rec.reasoning}")
    lines.append("")

    if brief.top_skills:
        lines.append("## Most Requested Skills (Counted Once Per Posting)")
        lines.append("| Skill | Category | Postings | Share |")
        lines.append("|---|---|---:|---:|")
        for s in brief.top_skills[:15]:
            lines.append(f"| {s.skill} | {s.category} | {s.posting_count} | {s.percentage}% |")
        lines.append("")

    if dm.top_employers:
        lines.append("## Top Hiring Employers")
        lines.append("| Employer | Postings | Sample Share |")
        lines.append("|---|---:|---:|")
        for emp in dm.top_employers[:10]:
            lines.append(f"| {emp.employer} | {emp.posting_count} | {emp.share_pct}% |")
        lines.append("")

    rn = brief.run_notes
    lines.append("## Run Notes & Methodology")
    lines.append(f"- **Original Request:** {rn.original_request}")
    lines.append(f"- **Search Attempts:** {rn.search_attempts}")
    lines.append(f"- **Data Sources:** {', '.join(rn.data_sources) or 'None'}")
    if rn.clarification_questions:
        lines.append("- **Clarifications Asked & Answers:**")
        for q in rn.clarification_questions:
            lines.append(f"  - Q: {q}")
        for k, v in rn.clarification_answers.items():
            lines.append(f"  - A ({k}): {v}")
    if rn.search_modifications:
        lines.append(f"- **Search Modifications:** {'; '.join(rn.search_modifications)}")
    if rn.assumptions:
        lines.append("- **Assumptions:**")
        for a in rn.assumptions:
            lines.append(f"  - {a}")
    if rn.data_limitations:
        lines.append("- **Data Limitations:**")
        for lim in rn.data_limitations:
            lines.append(f"  - {lim}")
    if rn.warnings:
        lines.append("- **Warnings:**")
        for w in rn.warnings:
            lines.append(f"  - {w}")
    if rn.errors:
        lines.append("- **Errors:**")
        for err in rn.errors:
            lines.append(f"  - {err}")

    return "\n".join(lines).strip() + "\n"
