import { Link } from "react-router-dom";
import { Sparkles } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useActiveSession } from "../hooks/useActiveSession";

export function SkillsIntelligencePage() {
  const { activeReport } = useActiveSession();
  const brief = activeReport?.brief;

  if (!brief) {
    return (
      <div className="rounded-2xl border border-[#E9E7F1] bg-white p-10 text-center shadow-sm">
        <Sparkles className="mx-auto h-8 w-8 text-[#5546C7]" />
        <h1 className="mt-3 text-xl font-bold text-[#242238]">Skills Intelligence</h1>
        <p className="mt-2 text-sm text-[#77758B]">
          Complete a market analysis to see ranked, normalized skills counted once per posting.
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

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#242238]">
            Skills Intelligence — {brief.role}
          </h1>
          <p className="mt-1 text-sm text-[#77758B]">
            Extracted across {brief.demand_metrics.total_relevant} postings in {brief.location}. Synonyms normalized and counted strictly once per posting.
          </p>
        </div>
        <Link
          to={`/analysis/${brief.thread_id}`}
          className="rounded-lg border border-[#E9E7F1] bg-white px-3.5 py-2 text-xs font-semibold text-[#5546C7] hover:bg-[#EFEDFA]"
        >
          Open Full Brief
        </Link>
      </div>

      <section className="rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm">
        <h2 className="text-sm font-semibold text-[#242238]">Skill Frequency Distribution</h2>
        <div className="mt-4 h-80 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={brief.top_skills.slice(0, 12)} layout="vertical" margin={{ left: 24, right: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E9E7F1" horizontal={false} />
              <XAxis type="number" unit="%" tick={{ fontSize: 11, fill: "#77758B" }} />
              <YAxis type="category" dataKey="skill" width={120} tick={{ fontSize: 11, fill: "#242238" }} />
              <Tooltip />
              <Bar dataKey="percentage" name="Share (%)" radius={[0, 6, 6, 0]}>
                {brief.top_skills.slice(0, 12).map((_, idx) => (
                  <Cell key={idx} fill={idx < 3 ? "#5546C7" : "#17A897"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section className="rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm">
        <h2 className="text-sm font-semibold text-[#242238]">All Ranked Skills</h2>
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {brief.top_skills.map((s) => (
            <div
              key={s.skill}
              className="flex items-center justify-between rounded-lg border border-[#E9E7F1] bg-[#F7F5FF]/50 px-3.5 py-2.5"
            >
              <div>
                <div className="text-sm font-semibold text-[#242238]">{s.skill}</div>
                <div className="text-[11px] text-[#77758B]">{s.category}</div>
              </div>
              <div className="text-right">
                <div className="text-sm font-bold text-[#5546C7]">{s.percentage}%</div>
                <div className="text-[11px] text-[#77758B]">{s.posting_count} postings</div>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
