import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Briefcase,
  Building2,
  FileBarChart2,
  Search,
  Sparkles,
  TrendingUp,
  Wallet,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useActiveSession } from "../hooks/useActiveSession";
import { extractErrorMessage, startAnalysis } from "../services/api";
import { formatCurrencyAmount, formatShortDate } from "../utils/formatters";
import { OutlookBadge } from "../components/ConfidenceBadge";

const DEMO_SKILLS = [
  { skill: "SQL", percentage: 82 },
  { skill: "Python", percentage: 68 },
  { skill: "Tableau", percentage: 54 },
  { skill: "Power BI", percentage: 46 },
  { skill: "Excel", percentage: 41 },
];

const DEMO_DEMAND = [
  { label: "Last 24h", count: 8 },
  { label: "2-7 days", count: 22 },
  { label: "8-14 days", count: 12 },
  { label: "15-30+ days", count: 6 },
];

export function LandingPage() {
  const navigate = useNavigate();
  const { health, history, activeReport, refreshGlobal } = useActiveSession();

  const [nlQuery, setNlQuery] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const brief = activeReport?.brief || null;
  const isDemoPreview = brief === null;

  const jobsAnalysedValue = brief
    ? String(brief.demand_metrics.total_relevant)
    : health && health.total_jobs_analysed > 0
    ? String(health.total_jobs_analysed)
    : "48";

  const activeEmployersValue = brief ? String(brief.demand_metrics.unique_employers) : "24";

  const medianSalaryValue = brief
    ? brief.salary_metrics.has_sufficient_data
      ? formatCurrencyAmount(brief.salary_metrics.median_salary, brief.salary_metrics.target_currency)
      : "Insufficient"
    : "$118,000";

  const topSkillsSummary = brief
    ? brief.top_skills
        .slice(0, 3)
        .map((s) => s.skill)
        .join(", ") || "N/A"
    : "SQL, Python, Tableau";

  const chartSkills = brief ? brief.top_skills.slice(0, 6) : DEMO_SKILLS;
  const chartDemand = brief
    ? brief.demand_metrics.recency_buckets.map((b) => ({ label: b.label, count: b.count }))
    : DEMO_DEMAND;

  const handleQuickLaunch = async (e: FormEvent) => {
    e.preventDefault();
    const prompt = nlQuery.trim();
    if (!prompt) {
      navigate("/new");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const status = await startAnalysis({
        natural_language_request: prompt,
        role: "",
        location: "",
        seniority: "",
        experience: "",
        employment_type: "",
        work_mode: "",
        currency: "",
        additional_requirements: "",
      });
      await refreshGlobal();
      navigate(`/analysis/${status.thread_id}`);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Enterprise Hero Section */}
      <section className="rounded-2xl border border-[#E9E7F1] bg-white p-6 shadow-sm sm:p-8 lg:p-10">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EFEDFA] px-3 py-1 text-xs font-semibold text-[#5546C7]">
            <Sparkles className="h-3.5 w-3.5" />
            TalentScope AI · Recruitment Market Intelligence
          </span>

          <h1 className="mt-4 text-3xl font-bold tracking-tight text-[#242238] sm:text-4xl">
            Understand your talent market before you hire.
          </h1>

          <p className="mt-3 text-base leading-relaxed text-[#77758B]">
            Discover hiring demand, salary benchmarks and in-demand skills through AI-powered
            market intelligence.
          </p>

          {/* Natural-Language Search Launcher */}
          <form onSubmit={handleQuickLaunch} className="mt-6">
            <label htmlFor="hero-nl-search" className="sr-only">
              Enter a natural-language hiring request
            </label>
            <div className="flex flex-col gap-3 sm:flex-row">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-[#77758B]" />
                <input
                  id="hero-nl-search"
                  type="text"
                  value={nlQuery}
                  onChange={(e) => setNlQuery(e.target.value)}
                  placeholder="Find Senior Data Analysts in Bangalore with 3–5 years of experience."
                  className="w-full rounded-xl border border-[#E9E7F1] bg-[#F7F5FF] py-3 pl-10 pr-4 text-sm text-[#242238] placeholder:text-[#77758B] focus:border-[#5546C7] focus:bg-white focus:outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#5546C7] px-5 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-[#40338F] disabled:opacity-60 shrink-0"
              >
                <span>{submitting ? "Launching..." : "Start Market Analysis"}</span>
                <ArrowRight className="h-4 w-4" />
              </button>

              <Link
                to="/reports"
                className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#E9E7F1] bg-white px-4 py-3 text-sm font-semibold text-[#242238] transition-colors hover:bg-[#F7F5FF] shrink-0"
              >
                <FileBarChart2 className="h-4 w-4 text-[#5546C7]" />
                <span>Explore Reports</span>
              </Link>
            </div>
            {error && (
              <p role="alert" className="mt-2 text-xs text-rose-700">
                {error}
              </p>
            )}
          </form>
        </div>
      </section>

      {/* Metrics Strip */}
      <section aria-labelledby="kpi-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="kpi-heading" className="text-sm font-semibold text-[#242238]">
            {brief
              ? `Latest Analysis Snapshot · ${brief.role} (${brief.location})`
              : "Market Intelligence Snapshot"}
          </h2>
          {isDemoPreview ? (
            <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-800">
              Demonstration Data — run a live analysis to replace with real API metrics
            </span>
          ) : (
            <Link
              to={`/analysis/${brief.thread_id}`}
              className="text-xs font-semibold text-[#5546C7] hover:text-[#40338F]"
            >
              Open full brief →
            </Link>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#77758B]">Total Jobs Analysed</span>
              <span className="rounded-lg bg-[#EFEDFA] p-2 text-[#5546C7]">
                <Briefcase className="h-4 w-4" />
              </span>
            </div>
            <div className="mt-3 text-2xl font-bold text-[#242238]">{jobsAnalysedValue}</div>
            <p className="mt-1 text-xs text-[#17A897] font-medium">
              {isDemoPreview ? "Sample benchmark" : `${brief.demand_metrics.duplicates_removed} duplicates removed`}
            </p>
          </div>

          <div className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#77758B]">Active Hiring Employers</span>
              <span className="rounded-lg bg-[#EFEDFA] p-2 text-[#5546C7]">
                <Building2 className="h-4 w-4" />
              </span>
            </div>
            <div className="mt-3 text-2xl font-bold text-[#242238]">{activeEmployersValue}</div>
            <p className="mt-1 text-xs text-[#77758B]">
              {isDemoPreview ? "Sample benchmark" : `Top-3 share: ${brief.demand_metrics.top_3_concentration_pct}%`}
            </p>
          </div>

          <div className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#77758B]">Median Market Salary</span>
              <span className="rounded-lg bg-[#EFEDFA] p-2 text-[#5546C7]">
                <Wallet className="h-4 w-4" />
              </span>
            </div>
            <div className="mt-3 text-2xl font-bold text-[#242238]">{medianSalaryValue}</div>
            <p className="mt-1 text-xs text-[#77758B]">
              {isDemoPreview
                ? "Annualized USD sample"
                : `${brief.salary_metrics.disclosure_rate_pct}% pay disclosure`}
            </p>
          </div>

          <div className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#77758B]">Top In-Demand Skills</span>
              <span className="rounded-lg bg-teal-50 p-2 text-[#17A897]">
                <TrendingUp className="h-4 w-4" />
              </span>
            </div>
            <div className="mt-3 text-base font-bold text-[#242238] truncate" title={topSkillsSummary}>
              {topSkillsSummary}
            </div>
            <p className="mt-2 text-xs text-[#77758B]">Counted once per posting</p>
          </div>
        </div>
      </section>

      {/* Visual Analytics Preview */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#242238]">Top In-Demand Skills</h3>
            <span className="text-xs text-[#77758B]">
              {isDemoPreview ? "Demo preview" : "Live analysis"}
            </span>
          </div>
          <div className="mt-4 h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartSkills} layout="vertical" margin={{ left: 16, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E9E7F1" horizontal={false} />
                <XAxis type="number" unit="%" tick={{ fontSize: 11, fill: "#77758B" }} />
                <YAxis type="category" dataKey="skill" width={95} tick={{ fontSize: 11, fill: "#242238" }} />
                <Tooltip />
                <Bar dataKey="percentage" name="Share (%)" radius={[0, 6, 6, 0]}>
                  {chartSkills.map((_, idx) => (
                    <Cell key={idx} fill={idx === 0 ? "#5546C7" : idx < 3 ? "#6B5CE7" : "#17A897"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#242238]">Posting Recency Distribution</h3>
            <span className="text-xs text-[#77758B]">
              {isDemoPreview ? "Demo preview" : "Live analysis"}
            </span>
          </div>
          <div className="mt-4 h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartDemand}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E9E7F1" />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#77758B" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#77758B" }} />
                <Tooltip />
                <Bar dataKey="count" name="Postings" fill="#5546C7" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      {/* Recent Analyses Quick List */}
      <section className="rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between border-b border-[#E9E7F1] pb-4">
          <h2 className="text-base font-semibold text-[#242238]">Recent Market Analyses</h2>
          <Link to="/history" className="text-xs font-semibold text-[#5546C7] hover:text-[#40338F]">
            View all history →
          </Link>
        </div>

        {history.length === 0 ? (
          <div className="py-8 text-center">
            <p className="text-sm text-[#77758B]">
              No analyses executed in this session yet. Start one above or try a preset request.
            </p>
            <Link
              to="/new"
              className="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-[#5546C7] hover:text-[#40338F]"
            >
              <span>Create new market analysis</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        ) : (
          <div className="mt-3 divide-y divide-[#E9E7F1]">
            {history.slice(0, 5).map((item) => (
              <div key={item.thread_id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Link
                      to={`/analysis/${item.thread_id}`}
                      className="text-sm font-semibold text-[#242238] hover:text-[#5546C7]"
                    >
                      {item.role} {item.location ? `— ${item.location}` : ""}
                    </Link>
                    {item.hiring_outlook && <OutlookBadge label={item.hiring_outlook} />}
                  </div>
                  <p className="mt-0.5 text-xs text-[#77758B]">
                    {formatShortDate(item.created_at)} · {item.postings_analysed} postings ·{" "}
                    <span className="font-mono">{item.thread_id}</span>
                  </p>
                </div>
                <Link
                  to={`/analysis/${item.thread_id}`}
                  className="rounded-lg border border-[#E9E7F1] px-3 py-1.5 text-xs font-semibold text-[#5546C7] hover:bg-[#EFEDFA]"
                >
                  Open
                </Link>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
