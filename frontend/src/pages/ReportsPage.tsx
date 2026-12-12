import { Link } from "react-router-dom";
import { ArrowRight, FileBarChart2, FileJson, FileText } from "lucide-react";
import { useActiveSession } from "../hooks/useActiveSession";
import { formatShortDate, triggerFileDownload } from "../utils/formatters";
import { OutlookBadge } from "../components/ConfidenceBadge";

export function ReportsPage() {
  const { history, activeReport, loadThreadReport } = useActiveSession();
  const completedRuns = history.filter((h) => h.status === "completed");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#242238]">Market Intelligence Reports</h1>
          <p className="mt-1 text-sm text-[#77758B]">
            Export validated JSON and client-ready Markdown market briefs.
          </p>
        </div>
        <Link
          to="/new"
          className="rounded-lg bg-[#5546C7] px-4 py-2 text-xs font-semibold text-white hover:bg-[#40338F]"
        >
          Generate New Report
        </Link>
      </div>

      {completedRuns.length === 0 ? (
        <div className="rounded-2xl border border-[#E9E7F1] bg-white p-10 text-center shadow-sm">
          <FileBarChart2 className="mx-auto h-8 w-8 text-[#5546C7]" />
          <p className="mt-3 text-sm text-[#77758B]">No completed reports in this session yet.</p>
          <Link
            to="/new"
            className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-[#5546C7]"
          >
            <span>Start Market Analysis</span>
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="space-y-3 lg:col-span-1">
            {completedRuns.map((item) => {
              const selected = activeReport?.thread_id === item.thread_id;
              return (
                <button
                  key={item.thread_id}
                  type="button"
                  onClick={() => loadThreadReport(item.thread_id)}
                  className={`w-full rounded-xl border p-4 text-left transition-colors ${
                    selected
                      ? "border-[#5546C7] bg-[#EFEDFA]/70"
                      : "border-[#E9E7F1] bg-white hover:bg-[#F7F5FF]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-[#242238]">{item.role}</span>
                    {item.hiring_outlook && <OutlookBadge label={item.hiring_outlook} />}
                  </div>
                  <div className="mt-1 text-xs text-[#77758B]">
                    {item.location} · {item.postings_analysed} postings · {formatShortDate(item.created_at)}
                  </div>
                </button>
              );
            })}
          </div>

          <div className="lg:col-span-2">
            {activeReport ? (
              <div className="rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E9E7F1] pb-4">
                  <div>
                    <h2 className="text-base font-bold text-[#242238]">
                      {activeReport.brief.role} — {activeReport.brief.location}
                    </h2>
                    <p className="font-mono text-xs text-[#77758B]">{activeReport.thread_id}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        triggerFileDownload(
                          `market_brief_${activeReport.thread_id}.json`,
                          JSON.stringify(activeReport.brief, null, 2),
                          "application/json"
                        )
                      }
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[#E9E7F1] px-3 py-1.5 text-xs font-semibold text-[#242238] hover:bg-[#F7F5FF]"
                    >
                      <FileJson className="h-3.5 w-3.5 text-[#5546C7]" />
                      <span>Download JSON</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        triggerFileDownload(
                          `market_brief_${activeReport.thread_id}.md`,
                          activeReport.markdown,
                          "text/markdown"
                        )
                      }
                      className="inline-flex items-center gap-1.5 rounded-lg bg-[#5546C7] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#40338F]"
                    >
                      <FileText className="h-3.5 w-3.5" />
                      <span>Download Markdown</span>
                    </button>
                  </div>
                </div>

                <pre className="max-h-[540px] overflow-auto rounded-xl border border-[#E9E7F1] bg-[#F7F5FF] p-4 font-mono text-xs leading-relaxed text-[#242238] whitespace-pre-wrap">
                  {activeReport.markdown}
                </pre>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
