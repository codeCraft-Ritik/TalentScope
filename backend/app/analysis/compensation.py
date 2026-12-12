"""Compensation normalization, FX conversion, and statistical analysis."""

from __future__ import annotations

import math
from typing import Iterable

from app.schemas.posting import JobPosting
from app.schemas.report import SalaryMetrics

# Reference FX rates to USD (static baseline used when live FX feed is not connected).
# Any conversion explicitly discloses this baseline rate table in run assumptions.
REFERENCE_RATES_TO_USD: dict[str, float] = {
    "USD": 1.0,
    "INR": 0.0118,  # ~84.7 INR per USD
    "GBP": 1.27,
    "EUR": 1.08,
    "CAD": 0.72,
    "AUD": 0.65,
    "SGD": 0.75,
}

ANNUAL_MULTIPLIERS: dict[str, float] = {
    "annual": 1.0,
    "monthly": 12.0,
    "daily": 260.0,
    "hourly": 2080.0,  # 40 hrs/week * 52 weeks
}


def _percentile(sorted_values: list[float], q: float) -> float:
    """Compute linear-interpolated percentile (0 <= q <= 100) on pre-sorted values."""
    if not sorted_values:
        raise ValueError("Cannot compute percentile of empty list.")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * (q / 100.0)
    lower = math.floor(pos)
    upper = math.ceil(pos)
    if lower == upper:
        return sorted_values[lower]
    fraction = pos - lower
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * fraction


def convert_currency(amount: float, from_currency: str, to_currency: str) -> float | None:
    """Convert amount between supported currencies using reference FX rates."""
    src = (from_currency or "USD").upper()
    dst = (to_currency or "USD").upper()
    if src == dst:
        return amount
    if src not in REFERENCE_RATES_TO_USD or dst not in REFERENCE_RATES_TO_USD:
        return None
    usd_amount = amount * REFERENCE_RATES_TO_USD[src]
    return usd_amount / REFERENCE_RATES_TO_USD[dst]


def annualize_salary(amount: float, period: str) -> float | None:
    """Convert hourly, daily, monthly, or annual pay into an annualized figure."""
    multiplier = ANNUAL_MULTIPLIERS.get(period)
    if multiplier is None or amount <= 0:
        return None
    return amount * multiplier


def _build_distribution_buckets(values: list[float], currency: str) -> list[dict[str, object]]:
    if len(values) < 2:
        return []
    low = min(values)
    high = max(values)
    if math.isclose(low, high):
        return [{"range": f"{int(low):,} {currency}", "count": len(values)}]

    num_buckets = min(6, max(3, int(math.sqrt(len(values)))))
    step = (high - low) / num_buckets
    buckets: list[dict[str, object]] = []
    for idx in range(num_buckets):
        b_start = low + idx * step
        b_end = high if idx == num_buckets - 1 else low + (idx + 1) * step
        count = sum(
            1
            for v in values
            if (v >= b_start and (v < b_end or (idx == num_buckets - 1 and v <= b_end)))
        )
        buckets.append(
            {
                "range": f"{round(b_start):,} - {round(b_end):,}",
                "min": round(b_start, 2),
                "max": round(b_end, 2),
                "count": count,
            }
        )
    return buckets


def compute_salary_metrics(
    postings: Iterable[JobPosting],
    target_currency: str = "USD",
    include_predicted: bool = False,
) -> SalaryMetrics:
    """Compute standardized annual compensation stats in a single currency."""
    posting_list = list(postings)
    total = len(posting_list)
    dst_currency = (target_currency or "USD").upper()

    if total == 0:
        return SalaryMetrics(target_currency=dst_currency)

    normalized_midpoints: list[float] = []
    normalized_mins: list[float] = []
    normalized_maxes: list[float] = []
    used_periods: set[str] = set()
    used_fx: set[tuple[str, str]] = set()
    predicted_excluded = 0

    for p in posting_list:
        if p.salary_min is None and p.salary_max is None:
            continue
        if p.salary_is_predicted and not include_predicted:
            predicted_excluded += 1
            continue
        if p.salary_period == "unknown":
            continue

        s_min = p.salary_min if p.salary_min is not None else p.salary_max
        s_max = p.salary_max if p.salary_max is not None else p.salary_min
        if s_min is None or s_max is None or s_min <= 0 or s_max <= 0:
            continue
        if s_min > s_max:
            s_min, s_max = s_max, s_min

        ann_min = annualize_salary(s_min, p.salary_period)
        ann_max = annualize_salary(s_max, p.salary_period)
        if ann_min is None or ann_max is None:
            continue

        src_curr = (p.salary_currency or dst_currency).upper()
        conv_min = convert_currency(ann_min, src_curr, dst_currency)
        conv_max = convert_currency(ann_max, src_curr, dst_currency)
        if conv_min is None or conv_max is None:
            continue

        # Sanity bound to reject scraped noise (e.g. <$1,000 USD equivalent/year or >$2M USD/year)
        usd_check = convert_currency((conv_min + conv_max) / 2.0, dst_currency, "USD") or 0.0
        if usd_check < 1_000 or usd_check > 2_000_000:
            continue

        used_periods.add(p.salary_period)
        if src_curr != dst_currency:
            used_fx.add((src_curr, dst_currency))

        normalized_mins.append(conv_min)
        normalized_maxes.append(conv_max)
        normalized_midpoints.append((conv_min + conv_max) / 2.0)

    disclosed = len(normalized_midpoints)
    disclosure_rate = round((disclosed / total) * 100.0, 1) if total > 0 else 0.0

    assumptions: list[str] = [
        f"All valid salaries standardized to annual {dst_currency} before computing percentiles."
    ]
    if "hourly" in used_periods:
        assumptions.append("Hourly rates annualized assuming 2,080 hours/year (40 hrs/week x 52 weeks).")
    if "daily" in used_periods:
        assumptions.append("Daily rates annualized assuming 260 working days/year.")
    if "monthly" in used_periods:
        assumptions.append("Monthly salaries annualized assuming 12 months/year.")
    if predicted_excluded > 0:
        assumptions.append(
            f"Excluded {predicted_excluded} API-predicted salary estimates so figures reflect employer-disclosed pay."
        )
    for src, dst in sorted(used_fx):
        rate_src = REFERENCE_RATES_TO_USD.get(src, 1.0)
        rate_dst = REFERENCE_RATES_TO_USD.get(dst, 1.0)
        assumptions.append(
            f"Converted {src} to {dst} using static reference FX rate ({src}->{dst} = {rate_src / rate_dst:.4f}); "
            "live spot FX is not queried."
        )

    if disclosed == 0:
        return SalaryMetrics(
            target_currency=dst_currency,
            disclosed_count=0,
            disclosure_rate_pct=0.0,
            predicted_excluded_count=predicted_excluded,
            conversion_assumptions=assumptions,
            has_sufficient_data=False,
        )

    sorted_mids = sorted(normalized_midpoints)
    p25 = round(_percentile(sorted_mids, 25), 2)
    median = round(_percentile(sorted_mids, 50), 2)
    p75 = round(_percentile(sorted_mids, 75), 2)

    return SalaryMetrics(
        target_currency=dst_currency,
        period="annual",
        disclosed_count=disclosed,
        disclosure_rate_pct=disclosure_rate,
        predicted_excluded_count=predicted_excluded,
        min_salary=round(min(normalized_mins), 2),
        max_salary=round(max(normalized_maxes), 2),
        median_salary=median,
        p25_salary=p25,
        p75_salary=p75,
        middle_50_range=(p25, p75),
        distribution_buckets=_build_distribution_buckets(sorted_mids, dst_currency),
        conversion_assumptions=assumptions,
        has_sufficient_data=disclosed >= 3,
    )
