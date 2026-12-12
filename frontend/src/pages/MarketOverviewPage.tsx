import { Link } from "react-router-dom";
import { ArrowRight, LayoutDashboard } from "lucide-react";
import { useActiveSession } from "../hooks/useActiveSession";
import { MarketDashboard } from "../components/MarketDashboard";

export function MarketOverviewPage() {
  const { activeReport, activeThreadId } = useActiveSession();

  if (!activeReport) {
    return (
      <div className="rounded-2xl border border-[#E9E7F1] bg-white p-10 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-[#EFEDFA] text-[#5546C7]">
          <LayoutDashboard className="h-6 w-6" />
        </div>
        <h1 className="mt-4 text-xl font-bold text-[#242238]">Market Overview</h1>
        <p className="mt-2 text-sm text-[#77758B]">
          {activeThreadId
            ? "Your active analysis is still in progress or awaiting approval."
            : "Run a market analysis to populate live demand, compensation, and skills intelligence."}
        </p>
        <div className="mt-5 flex justify-center gap-3">
          {activeThreadId ? (
            <Link
              to={`/analysis/${activeThreadId}`}
              className="inline-flex items-center gap-2 rounded-lg bg-[#5546C7] px-4 py-2 text-sm font-semibold text-white hover:bg-[#40338F]"
            >
              <span>Resume Active Workflow</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          ) : (
            <Link
              to="/new"
              className="inline-flex items-center gap-2 rounded-lg bg-[#5546C7] px-4 py-2 text-sm font-semibold text-white hover:bg-[#40338F]"
            >
              <span>Start Market Analysis</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          )}
        </div>
      </div>
    );
  }

  return <MarketDashboard brief={activeReport.brief} markdown={activeReport.markdown} />;
}
