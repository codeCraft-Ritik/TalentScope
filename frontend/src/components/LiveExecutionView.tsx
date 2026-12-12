import { AlertTriangle, CheckCircle2, Loader2, Terminal } from "lucide-react";
import type { AnalysisStatusResponse } from "../types/market";

const PIPELINE_STAGES = [
  { key: "intake_request", label: "Understanding hiring request" },
  { key: "assess_request_clarity", label: "Assessing request clarity" },
  { key: "plan_job_search", label: "Drafting search plan" },
  { key: "fetch_job_postings", label: "Collecting job postings" },
  { key: "deduplicate_postings", label: "Deduplicating & filtering" },
  { key: "evaluate_posting_volume", label: "Evaluating sample coverage" },
  { key: "merge_batch_results", label: "Running parallel batch analysis" },
  { key: "calculate_market_metrics", label: "Computing salary & skill metrics" },
  { key: "generate_market_brief", label: "Drafting market brief" },
  { key: "finalize_report", label: "Finalizing report" },
];

export function LiveExecutionView({ status }: { status: AnalysisStatusResponse }) {
  const completedNodes = new Set(status.execution_logs.map((l) => l.node));

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between border-b border-[#E9E7F1] pb-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#EFEDFA] text-[#5546C7]">
              {status.status === "failed" ? (
                <AlertTriangle className="h-5 w-5 text-rose-600" />
              ) : (
                <Loader2 className="h-5 w-5 animate-spin" />
              )}
            </div>
            <div>
              <h2 className="text-base font-semibold text-[#242238]">
                {status.status === "failed"
                  ? "Analysis halted safely"
                  : `Collecting & analysing market data for ${status.role}`}
              </h2>
              <p className="text-xs text-[#77758B]">
                Active node: <span className="font-mono text-[#5546C7]">{status.current_stage}</span>
                {status.search_attempt > 1 ? ` · Broadening retry #${status.search_attempt - 1}` : ""}
              </p>
            </div>
          </div>

          <span className="rounded-lg bg-[#EFEDFA] px-3 py-1 font-mono text-xs font-semibold text-[#5546C7]">
            {status.postings_count} postings
          </span>
        </div>

        <ol className="mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          {PIPELINE_STAGES.map((stage) => {
            const isDone = completedNodes.has(stage.key);
            const isActive = status.current_stage === stage.key && status.status === "running";
            return (
              <li
                key={stage.key}
                className={`flex items-center gap-2.5 rounded-lg border px-3 py-2.5 text-sm ${
                  isDone
                    ? "border-teal-200 bg-teal-50/50 text-[#17A897] font-medium"
                    : isActive
                    ? "border-[#5546C7] bg-[#EFEDFA] text-[#5546C7] font-semibold"
                    : "border-[#E9E7F1] bg-[#F7F5FF]/50 text-[#77758B]"
                }`}
              >
                {isDone ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-[#17A897]" />
                ) : isActive ? (
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#5546C7]" />
                ) : (
                  <span className="ml-1 mr-1 h-2 w-2 shrink-0 rounded-full bg-[#E9E7F1]" />
                )}
                <span>{stage.label}</span>
              </li>
            );
          })}
        </ol>

        {(status.errors.length > 0 || status.warnings.length > 0) && (
          <div className="mt-4 space-y-2">
            {status.errors.map((err, i) => (
              <div
                key={`err-${i}`}
                className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
              >
                {err}
              </div>
            ))}
            {status.warnings.map((w, i) => (
              <div
                key={`warn-${i}`}
                className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800"
              >
                {w}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-xl border border-[#E9E7F1] bg-white p-4 shadow-sm">
        <div className="mb-2.5 flex items-center gap-2 text-xs font-semibold text-[#242238]">
          <Terminal className="h-3.5 w-3.5 text-[#5546C7]" />
          <span>LangGraph Execution Trace</span>
        </div>
        <div className="max-h-56 space-y-1.5 overflow-y-auto rounded-lg bg-[#F7F5FF] p-3 font-mono text-xs">
          {status.execution_logs.map((ev, idx) => (
            <div key={idx} className="flex gap-2">
              <span className="shrink-0 font-semibold text-[#5546C7]">[{ev.node}]</span>
              <span
                className={
                  ev.level === "error"
                    ? "text-rose-700"
                    : ev.level === "warning"
                    ? "text-amber-700"
                    : "text-[#242238]"
                }
              >
                {ev.message}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
