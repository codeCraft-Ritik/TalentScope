import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Briefcase,
  Building2,
  CheckCircle2,
  ExternalLink,
  FileJson,
  FileText,
  Info,
  Lightbulb,
  Wallet,
} from "lucide-react";
import type { MarketBrief } from "../types/market";
import { formatCurrencyAmount, formatShortDate, triggerFileDownload } from "../utils/formatters";
import { ConfidenceBadge, OutlookBadge } from "./ConfidenceBadge";

interface MarketDashboardProps {
  brief: MarketBrief;
  markdown: string;
}

export function MarketDashboard({ brief, markdown }: MarketDashboardProps) {
  const { demand_metrics: demand, salary_metrics: salary, top_skills: skills, run_notes: notes } = brief;
  const currency = salary.target_currency || "USD";

  const handleDownloadJson = () => {
    triggerFileDownload(
      `market_brief_${brief.thread_id}.json`,
      JSON.stringify(brief, null, 2),
      "application/json"
    );
  };

  const handleDownloadMarkdown = () => {
    triggerFileDownload(`market_brief_${brief.thread_id}.md`, markdown, "text/markdown");
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-6"
    >
      {/* Brief Executive Header */}
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-[#E9E7F1] bg-white p-6 shadow-sm lg:flex-row lg:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-bold tracking-tight text-[#242238] sm:text-2xl">
              {brief.role} — {brief.location}
            </h1>
            <OutlookBadge label={brief.hiring_outlook.label} />
          </div>
          <p className="mt-2 max-w-3xl text-sm leading-relaxed text-[#77758B]">{brief.summary}</p>
          <p className="mt-2 text-xs text-[#77758B]">
            Generated {formatShortDate(brief.generated_at)} · Thread{" "}
            <span className="font-mono text-[#5546C7]">{brief.thread_id}</span> · {demand.sample_note}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Link
            to={`/analysis/${brief.thread_id}/evidence`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#E9E7F1] bg-white px-3.5 py-2 text-xs font-semibold text-[#242238] hover:bg-[#F7F5FF]"
          >
            <ExternalLink className="h-3.5 w-3.5 text-[#5546C7]" />
            <span>Inspect {demand.total_relevant} Postings</span>
          </Link>
          <button
            type="button"
            onClick={handleDownloadJson}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#E9E7F1] bg-white px-3.5 py-2 text-xs font-semibold text-[#242238] hover:bg-[#F7F5FF]"
          >
            <FileJson className="h-3.5 w-3.5 text-[#5546C7]" />
            <span>JSON</span>
          </button>
          <button
            type="button"
            onClick={handleDownloadMarkdown}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#5546C7] px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-[#40338F]"
          >
            <FileText className="h-3.5 w-3.5" />
            <span>Markdown Brief</span>
          </button>
        </div>
      </div>

      {/* Overview KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#E9E7F1] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-[#77758B]">
            <span>Relevant Postings Analysed</span>
            <Briefcase className="h-4 w-4 text-[#5546C7]" />
          </div>
          <div className="mt-2 text-2xl font-bold text-[#242238]">{demand.total_relevant}</div>
          <p className="mt-1 text-xs text-[#77758B]">
            {demand.total_fetched} fetched · {demand.duplicates_removed} duplicates removed
          </p>
        </div>

        <div className="rounded-xl border border-[#E9E7F1] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-[#77758B]">
            <span>Unique Employers</span>
            <Building2 className="h-4 w-4 text-[#5546C7]" />
          </div>
          <div className="mt-2 text-2xl font-bold text-[#242238]">{demand.unique_employers}</div>
          <p className="mt-1 text-xs text-[#77758B]">
            Top-3 concentration: {demand.top_3_concentration_pct}%
          </p>
        </div>

        <div className="rounded-xl border border-[#E9E7F1] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-[#77758B]">
            <span>Median Annual Pay ({currency})</span>
            <Wallet className="h-4 w-4 text-[#5546C7]" />
          </div>
          <div className="mt-2 text-2xl font-bold text-[#242238]">
            {salary.has_sufficient_data
              ? formatCurrencyAmount(salary.median_salary, currency)
              : "Insufficient"}
          </div>
          <p className="mt-1 text-xs text-[#77758B]">
            {salary.disclosure_rate_pct}% disclosure ({salary.disclosed_count} postings)
          </p>
        </div>

        <div className="rounded-xl border border-[#E9E7F1] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-[#77758B]">
            <span>Hiring Outlook</span>
            <CheckCircle2 className="h-4 w-4 text-[#17A897]" />
          </div>
          <div className="mt-2">
            <OutlookBadge label={brief.hiring_outlook.label} />
          </div>
          <p className="mt-1.5 text-xs text-[#77758B] line-clamp-2">
            {brief.hiring_outlook.one_line_reason}
          </p>
        </div>
      </div>

      {/* Recommendations + Evidence-Backed Insights */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="rounded-xl border border-[#5546C7]/25 bg-[#F7F5FF] p-5 shadow-sm lg:col-span-1">
          <div className="flex items-center gap-2 text-sm font-semibold text-[#242238]">
            <Lightbulb className="h-4 w-4 text-[#5546C7]" />
            <h2>AI Recruiting Recommendations</h2>
          </div>

          <dl className="mt-4 space-y-4 text-sm">
            <div>
              <dt className="text-xs font-medium text-[#77758B]">Suggested Job Title</dt>
              <dd className="mt-1 font-semibold text-[#242238]">
                {brief.recommendations.suggested_job_title}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-[#77758B]">Recommended Salary Band</dt>
              <dd className="mt-1 font-semibold text-[#5546C7]">
                {brief.recommendations.recommended_salary_band}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-[#77758B]">Top Skills to Lead With</dt>
              <dd className="mt-1.5 flex flex-wrap gap-1.5">
                {brief.recommendations.top_skills_to_highlight.map((skill) => (
                  <span
                    key={skill}
                    className="rounded-md border border-[#5546C7]/25 bg-white px-2.5 py-0.5 text-xs font-semibold text-[#5546C7]"
                  >
                    {skill}
                  </span>
                ))}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium text-[#77758B]">Reasoning</dt>
              <dd className="mt-1 text-xs leading-relaxed text-[#242238]/85">
                {brief.recommendations.reasoning}
              </dd>
            </div>
          </dl>
        </section>

        <section className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#242238]">Evidence-Backed Market Insights</h2>
            <span className="text-xs text-[#77758B]">Confidence linked to posting count</span>
          </div>

          <div className="mt-4 space-y-3">
            {brief.insights.map((ins, idx) => (
              <div key={idx} className="rounded-xl border border-[#E9E7F1] bg-[#F7F5FF]/50 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <ConfidenceBadge level={ins.confidence} />
                    <span className="font-mono text-xs font-medium text-[#5546C7]">
                      {ins.supporting_postings} supporting postings
                    </span>
                  </div>
                </div>
                <p className="mt-2 text-sm font-semibold text-[#242238]">{ins.finding}</p>
                <p className="mt-1 text-xs text-[#242238]/80">
                  <span className="font-semibold">Evidence:</span> {ins.evidence}
                </p>
                {ins.caveat && (
                  <p className="mt-1 text-xs text-[#77758B]">
                    <span className="font-medium">Caveat:</span> {ins.caveat}
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Compensation & Skills Intelligence */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#242238]">
              Salary Distribution & Middle 50% ({currency}, Annual)
            </h2>
            <span className="text-xs text-[#77758B]">{salary.disclosed_count} disclosed</span>
          </div>

          {salary.disclosed_count > 0 ? (
            <>
              <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-lg border border-[#E9E7F1] bg-[#F7F5FF]/50 p-3">
                  <div className="text-[11px] text-[#77758B]">Min</div>
                  <div className="mt-0.5 text-sm font-bold text-[#242238]">
                    {formatCurrencyAmount(salary.min_salary, currency)}
                  </div>
                </div>
                <div className="rounded-lg border border-[#E9E7F1] bg-[#F7F5FF]/50 p-3">
                  <div className="text-[11px] text-[#77758B]">25th Pct</div>
                  <div className="mt-0.5 text-sm font-bold text-[#242238]">
                    {formatCurrencyAmount(salary.p25_salary, currency)}
                  </div>
                </div>
                <div className="rounded-lg border border-[#5546C7]/30 bg-[#EFEDFA] p-3">
                  <div className="text-[11px] font-semibold text-[#5546C7]">Median</div>
                  <div className="mt-0.5 text-sm font-bold text-[#40338F]">
                    {formatCurrencyAmount(salary.median_salary, currency)}
                  </div>
                </div>
                <div className="rounded-lg border border-[#E9E7F1] bg-[#F7F5FF]/50 p-3">
                  <div className="text-[11px] text-[#77758B]">75th Pct</div>
                  <div className="mt-0.5 text-sm font-bold text-[#242238]">
                    {formatCurrencyAmount(salary.p75_salary, currency)}
                  </div>
                </div>
              </div>

              {salary.distribution_buckets.length > 0 && (
                <div className="mt-4 h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={salary.distribution_buckets}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E9E7F1" />
                      <XAxis dataKey="range" tick={{ fontSize: 11, fill: "#77758B" }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#77758B" }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Postings" fill="#5546C7" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </>
          ) : (
            <div className="mt-6 rounded-xl border border-dashed border-[#E9E7F1] bg-[#F7F5FF] p-6 text-center text-sm text-[#77758B]">
              No verified employer-disclosed salaries found in this sample.
            </div>
          )}

          {salary.conversion_assumptions.length > 0 && (
            <ul className="mt-4 space-y-1 border-t border-[#E9E7F1] pt-3 text-xs text-[#77758B]">
              {salary.conversion_assumptions.map((a, idx) => (
                <li key={idx} className="flex items-start gap-1.5">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5546C7]" />
                  <span>{a}</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#242238]">Most Requested Skills</h2>
            <span className="text-xs text-[#77758B]">Counted once per posting</span>
          </div>

          {skills.length > 0 ? (
            <div className="mt-4 h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={skills.slice(0, 10)} layout="vertical" margin={{ left: 20, right: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E9E7F1" horizontal={false} />
                  <XAxis type="number" unit="%" tick={{ fontSize: 11, fill: "#77758B" }} />
                  <YAxis type="category" dataKey="skill" width={110} tick={{ fontSize: 11, fill: "#242238" }} />
                  <Tooltip
                    formatter={(val: number, _name, props) => [
                      `${val}% (${props.payload.posting_count} postings)`,
                      "Share",
                    ]}
                  />
                  <Bar dataKey="percentage" radius={[0, 6, 6, 0]}>
                    {skills.slice(0, 10).map((_, idx) => (
                      <Cell key={idx} fill={idx < 3 ? "#5546C7" : "#17A897"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="mt-6 rounded-xl border border-dashed border-[#E9E7F1] bg-[#F7F5FF] p-6 text-center text-sm text-[#77758B]">
              Insufficient job descriptions to extract ranked skills.
            </div>
          )}
        </section>
      </div>

      {/* Employer Hiring Activity & Posting Trends */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-[#242238]">Employer Hiring Activity</h2>
          {demand.top_employers.length > 0 ? (
            <div className="mt-4 h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={demand.top_employers.slice(0, 8)}
                  layout="vertical"
                  margin={{ left: 20, right: 16 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E9E7F1" horizontal={false} />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "#77758B" }} />
                  <YAxis type="category" dataKey="employer" width={130} tick={{ fontSize: 11, fill: "#242238" }} />
                  <Tooltip />
                  <Bar dataKey="posting_count" name="Postings" fill="#40338F" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="mt-4 text-sm text-[#77758B]">No employer breakdown available.</p>
          )}
        </section>

        <section className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-[#242238]">Job Posting Trends & Recency</h2>
          {demand.daily_trend.length > 1 ? (
            <div className="mt-4 h-48 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={demand.daily_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E9E7F1" />
                  <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#77758B" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#77758B" }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="count"
                    name="Postings"
                    stroke="#5546C7"
                    fill="#EFEDFA"
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : null}

          <div className="mt-4 space-y-2.5">
            {demand.recency_buckets.map((b) => (
              <div key={b.label} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-[#242238]">{b.label}</span>
                  <span className="font-mono text-[#77758B]">
                    {b.count} ({b.share_pct}%)
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-[#EFEDFA]">
                  <div
                    className="h-full rounded-full bg-[#5546C7]"
                    style={{ width: `${Math.min(100, b.share_pct)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Run Notes & Methodology */}
      <section className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-[#242238]">Run Notes & Audit Trail</h2>
        <div className="mt-4 grid grid-cols-1 gap-4 text-xs text-[#77758B] md:grid-cols-2">
          <div className="space-y-2">
            <div>
              <span className="font-semibold text-[#242238]">Original Request:</span> {notes.original_request}
            </div>
            <div>
              <span className="font-semibold text-[#242238]">Search Attempts:</span> {notes.search_attempts}
            </div>
            <div>
              <span className="font-semibold text-[#242238]">Data Sources:</span>{" "}
              {notes.data_sources.join(", ") || "None"}
            </div>
            {notes.clarification_questions.length > 0 && (
              <div>
                <span className="font-semibold text-[#242238]">Clarifications:</span>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {notes.clarification_questions.map((q, i) => (
                    <li key={i}>{q}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <div className="space-y-2">
            {notes.data_limitations.length > 0 && (
              <div>
                <span className="font-semibold text-[#242238]">Data Limitations:</span>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {notes.data_limitations.map((lim, i) => (
                    <li key={i}>{lim}</li>
                  ))}
                </ul>
              </div>
            )}
            {notes.warnings.length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-amber-900">
                <span className="font-semibold">Warnings:</span> {notes.warnings.join(" | ")}
              </div>
            )}
          </div>
        </div>
      </section>
    </motion.div>
  );
}
