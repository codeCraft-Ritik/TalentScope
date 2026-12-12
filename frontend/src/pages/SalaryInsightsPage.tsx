import { Link } from "react-router-dom";
import { Info, Wallet } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useActiveSession } from "../hooks/useActiveSession";
import { formatCurrencyAmount } from "../utils/formatters";

export function SalaryInsightsPage() {
  const { activeReport } = useActiveSession();
  const brief = activeReport?.brief;

  if (!brief) {
    return (
      <div className="rounded-2xl border border-[#E9E7F1] bg-white p-10 text-center shadow-sm">
        <Wallet className="mx-auto h-8 w-8 text-[#5546C7]" />
        <h1 className="mt-3 text-xl font-bold text-[#242238]">Salary Insights</h1>
        <p className="mt-2 text-sm text-[#77758B]">
          Run a market analysis to compute standardized annual pay percentiles and disclosure rates.
        </p>
        <Link
          to="/new"
          className="mt-4 inline-flex items-center rounded-lg bg-[#5546C7] px-4 py-2 text-sm font-semibold text-white hover:bg-[#40338F]"
        >
          Start Market Analysis
        </Link>
      </div>
    );
  }

  const sal = brief.salary_metrics;
  const currency = sal.target_currency || "USD";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#242238]">
            Salary Insights — {brief.role} ({brief.location})
          </h1>
          <p className="mt-1 text-sm text-[#77758B]">
            Standardized to annual {currency}. Disclosure rate: {sal.disclosure_rate_pct}% ({sal.disclosed_count} postings).
          </p>
        </div>
        <Link
          to={`/analysis/${brief.thread_id}`}
          className="rounded-lg border border-[#E9E7F1] bg-white px-3.5 py-2 text-xs font-semibold text-[#5546C7] hover:bg-[#EFEDFA]"
        >
          Open Full Brief
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        {[
          { label: "Minimum", val: sal.min_salary },
          { label: "25th Percentile", val: sal.p25_salary },
          { label: "Median", val: sal.median_salary, highlight: true },
          { label: "75th Percentile", val: sal.p75_salary },
          { label: "Maximum", val: sal.max_salary },
        ].map((card) => (
          <div
            key={card.label}
            className={`rounded-xl border p-4 shadow-sm ${
              card.highlight
                ? "border-[#5546C7]/40 bg-[#EFEDFA]"
                : "border-[#E9E7F1] bg-white"
            }`}
          >
            <div className="text-xs font-medium text-[#77758B]">{card.label}</div>
            <div className="mt-1.5 text-lg font-bold text-[#242238]">
              {formatCurrencyAmount(card.val, currency)}
            </div>
          </div>
        ))}
      </div>

      <section className="rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm">
        <h2 className="text-sm font-semibold text-[#242238]">Annual Compensation Distribution</h2>
        {sal.distribution_buckets.length > 0 ? (
          <div className="mt-4 h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sal.distribution_buckets}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E9E7F1" />
                <XAxis dataKey="range" tick={{ fontSize: 11, fill: "#77758B" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#77758B" }} />
                <Tooltip />
                <Bar dataKey="count" name="Postings" fill="#5546C7" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="mt-4 text-sm text-[#77758B]">
            Not enough disclosed salary data points to plot a distribution histogram.
          </p>
        )}

        <div className="mt-5 rounded-xl border border-[#E9E7F1] bg-[#F7F5FF] p-4">
          <h3 className="text-xs font-semibold text-[#242238]">Normalization & Conversion Assumptions</h3>
          <ul className="mt-2 space-y-1.5 text-xs text-[#77758B]">
            {sal.conversion_assumptions.map((a, idx) => (
              <li key={idx} className="flex items-start gap-1.5">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5546C7]" />
                <span>{a}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </div>
  );
}
