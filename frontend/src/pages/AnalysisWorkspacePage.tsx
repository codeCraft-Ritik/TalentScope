import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { useActiveSession } from "../hooks/useActiveSession";
import {
  approveSearchPlan,
  extractErrorMessage,
  fetchReport,
  fetchStatus,
  submitClarification,
} from "../services/api";
import type { AnalysisStatusResponse, ReportResponse, SearchPlan } from "../types/market";
import { AIAssistantPanel } from "../components/AIAssistantPanel";
import { ClarificationPanel } from "../components/ClarificationPanel";
import { LiveExecutionView } from "../components/LiveExecutionView";
import { MarketDashboard } from "../components/MarketDashboard";
import { SearchPlanPanel } from "../components/SearchPlanPanel";
import { WorkflowStepper } from "../components/WorkflowStepper";

export function AnalysisWorkspacePage() {
  const { threadId = "" } = useParams<{ threadId: string }>();
  const { setActiveThreadId, refreshGlobal } = useActiveSession();

  const [status, setStatus] = useState<AnalysisStatusResponse | null>(null);
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadState = useCallback(async () => {
    if (!threadId) return;
    try {
      const st = await fetchStatus(threadId);
      setStatus(st);
      setActiveThreadId(threadId);
      if (st.status === "completed" && st.has_report) {
        const rep = await fetchReport(threadId);
        setReport(rep);
        await refreshGlobal();
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [threadId, setActiveThreadId, refreshGlobal]);

  useEffect(() => {
    loadState();
  }, [loadState]);

  useEffect(() => {
    if (!status || status.status !== "running") return;
    const timer = window.setInterval(() => {
      loadState();
    }, 1000);
    return () => window.clearInterval(timer);
  }, [status, loadState]);

  const handleClarify = async (answers: Record<string, string>) => {
    setSubmitting(true);
    setError("");
    try {
      const updated = await submitClarification(threadId, answers);
      setStatus(updated);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleApprovePlan = async (planUpdate: Partial<SearchPlan> & { approved: boolean }) => {
    setSubmitting(true);
    setError("");
    try {
      const updated = await approveSearchPlan(threadId, planUpdate);
      setStatus(updated);
      if (updated.status === "completed" && updated.has_report) {
        const rep = await fetchReport(threadId);
        setReport(rep);
        await refreshGlobal();
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (error && !status) {
    return (
      <div className="mx-auto max-w-2xl rounded-xl border border-rose-200 bg-white p-6 text-center shadow-sm">
        <p className="text-sm font-medium text-rose-700">{error}</p>
        <Link to="/" className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-[#5546C7]">
          <ArrowLeft className="h-4 w-4" />
          Back to Home
        </Link>
      </div>
    );
  }

  if (!status) {
    return <div className="py-16 text-center text-sm text-[#77758B]">Loading analysis workspace...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#77758B] hover:text-[#242238]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Search History</span>
        </Link>
        <span className="rounded-md bg-[#EFEDFA] px-2.5 py-1 font-mono text-xs font-medium text-[#5546C7]">
          Session {status.thread_id}
        </span>
      </div>

      <WorkflowStepper status={status} />

      {error && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
          {error}
        </div>
      )}

      {/* Split Workspace: Primary Stage + Contextual AI Assistant Panel */}
      {status.status !== "completed" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2">
            {status.status === "awaiting_clarification" && (
              <ClarificationPanel
                role={status.role}
                location={status.location}
                questions={status.clarification_questions}
                isSubmitting={submitting}
                onSubmit={handleClarify}
              />
            )}

            {status.status === "awaiting_plan_approval" && status.search_plan && (
              <SearchPlanPanel
                plan={status.search_plan}
                isSubmitting={submitting}
                onApprove={handleApprovePlan}
              />
            )}

            {(status.status === "running" || status.status === "failed") && (
              <LiveExecutionView status={status} />
            )}
          </div>

          <div className="lg:col-span-1">
            <AIAssistantPanel status={status} />
          </div>
        </div>
      ) : (
        report && (
          <div className="space-y-6">
            <AIAssistantPanel status={status} brief={report.brief} />
            <MarketDashboard brief={report.brief} markdown={report.markdown} />
          </div>
        )
      )}
    </div>
  );
}
