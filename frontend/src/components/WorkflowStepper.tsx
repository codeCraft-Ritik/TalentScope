import { Check, Clock, Minus } from "lucide-react";
import type { AnalysisStatusResponse } from "../types/market";

const WORKFLOW_STEPS = [
  { id: 1, label: "Hiring Request" },
  { id: 2, label: "AI Clarification" },
  { id: 3, label: "Search Plan" },
  { id: 4, label: "Human Approval" },
  { id: 5, label: "Job Collection" },
  { id: 6, label: "Market Analysis" },
  { id: 7, label: "Final Intelligence Report" },
];

function deriveCurrentStep(status: AnalysisStatusResponse | null, fallbackStep = 1): number {
  if (!status) return fallbackStep;
  if (status.status === "awaiting_clarification") return 2;
  if (status.status === "awaiting_plan_approval") return 4;
  if (status.status === "completed") return 7;

  const stage = status.current_stage;
  if (stage === "intake_request" || stage === "assess_request_clarity") return 1;
  if (stage === "clarify_with_user" || stage === "validate_clarification") return 2;
  if (stage === "plan_job_search") return 3;
  if (stage === "approve_search_plan") return 4;
  if (stage === "fetch_job_postings" || stage === "deduplicate_postings" || stage === "evaluate_posting_volume" || stage === "broaden_search") {
    return 5;
  }
  if (stage === "analyse_postings" || stage === "merge_batch_results" || stage === "calculate_market_metrics" || stage === "generate_market_brief" || stage === "validate_market_brief") {
    return 6;
  }
  if (stage === "finalize_report" || stage === "completed") return 7;
  return 5;
}

interface WorkflowStepperProps {
  status?: AnalysisStatusResponse | null;
  activeStep?: number;
}

export function WorkflowStepper({ status = null, activeStep }: WorkflowStepperProps) {
  const currentStep = activeStep ?? deriveCurrentStep(status);
  const logs = new Set((status?.execution_logs || []).map((l) => l.node));
  const clarificationSkipped =
    currentStep >= 3 && !logs.has("clarify_with_user") && status?.status !== "awaiting_clarification";

  return (
    <nav aria-label="Analysis workflow progress" className="rounded-xl border border-[#E9E7F1] bg-white p-4 shadow-sm">
      <ol className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
        {WORKFLOW_STEPS.map((step) => {
          const isSkipped = step.id === 2 && clarificationSkipped && status !== null;
          const isDone =
            !isSkipped &&
            (status?.status === "completed" ? step.id <= 7 : step.id < currentStep);
          const isPausedHere =
            (status?.status === "awaiting_clarification" && step.id === 2) ||
            (status?.status === "awaiting_plan_approval" && step.id === 4);
          const isActive = !isDone && !isSkipped && step.id === currentStep;

          return (
            <li
              key={step.id}
              aria-current={isActive ? "step" : undefined}
              className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 text-xs transition-colors ${
                isPausedHere
                  ? "border-[#5546C7] bg-[#EFEDFA] text-[#40338F] font-semibold"
                  : isActive
                  ? "border-[#5546C7]/50 bg-[#F7F5FF] text-[#5546C7] font-semibold"
                  : isDone
                  ? "border-teal-200 bg-teal-50/60 text-[#17A897] font-medium"
                  : isSkipped
                  ? "border-[#E9E7F1] bg-slate-50 text-[#77758B]"
                  : "border-[#E9E7F1] bg-white text-[#77758B]"
              }`}
            >
              <span
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold ${
                  isPausedHere || isActive
                    ? "bg-[#5546C7] text-white"
                    : isDone
                    ? "bg-[#17A897] text-white"
                    : "bg-[#EFEDFA] text-[#77758B]"
                }`}
              >
                {isDone ? (
                  <Check className="h-3 w-3" />
                ) : isPausedHere ? (
                  <Clock className="h-3 w-3" />
                ) : isSkipped ? (
                  <Minus className="h-3 w-3" />
                ) : (
                  step.id
                )}
              </span>
              <span className="truncate leading-tight">
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
