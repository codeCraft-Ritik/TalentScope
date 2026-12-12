import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Clock, History, Search } from "lucide-react";
import { useActiveSession } from "../hooks/useActiveSession";
import { formatShortDate } from "../utils/formatters";
import { OutlookBadge } from "../components/ConfidenceBadge";

export function SearchHistoryPage() {
  const { history } = useActiveSession();
  const [filter, setFilter] = useState("");

  const filtered = history.filter((item) => {
    const q = filter.trim().toLowerCase();
    if (!q) return true;
    return (
      item.role.toLowerCase().includes(q) ||
      item.location.toLowerCase().includes(q) ||
      item.thread_id.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-[#242238]">Search History</h1>
          <p className="mt-1 text-sm text-[#77758B]">
            Resume paused LangGraph runs or inspect completed market intelligence briefs.
          </p>
        </div>
        <Link
          to="/new"
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#5546C7] px-4 py-2 text-xs font-semibold text-white hover:bg-[#40338F] self-start"
        >
          <span>New Market Analysis</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      <div className="rounded-xl border border-[#E9E7F1] bg-white p-4 shadow-sm">
        <label htmlFor="history-search" className="sr-only">
          Filter search history
        </label>
        <div className="relative max-w-md">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#77758B]" />
          <input
            id="history-search"
            type="search"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Search by role, location, or thread ID..."
            className="w-full rounded-lg border border-[#E9E7F1] bg-[#F7F5FF]/60 py-2 pl-9 pr-3 text-sm focus:border-[#5546C7] focus:bg-white focus:outline-none"
          />
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-[#E9E7F1] bg-white p-10 text-center shadow-sm">
          <History className="mx-auto h-8 w-8 text-[#77758B]" />
          <p className="mt-3 text-sm text-[#77758B]">No matching analyses in this session.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((item) => (
            <div
              key={item.thread_id}
              className="flex flex-col justify-between gap-4 rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm sm:flex-row sm:items-center"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <Link
                    to={`/analysis/${item.thread_id}`}
                    className="text-base font-semibold text-[#242238] hover:text-[#5546C7]"
                  >
                    {item.role} {item.location ? `— ${item.location}` : ""}
                  </Link>
                  {item.hiring_outlook && <OutlookBadge label={item.hiring_outlook} />}
                  <span className="rounded-full bg-[#EFEDFA] px-2.5 py-0.5 text-xs font-medium text-[#5546C7]">
                    {item.status.replace(/_/g, " ")}
                  </span>
                </div>
                {item.summary && (
                  <p className="mt-1.5 max-w-2xl text-xs text-[#77758B] line-clamp-2">{item.summary}</p>
                )}
                <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-[#77758B]">
                  <span className="font-mono">{item.thread_id}</span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {formatShortDate(item.created_at)}
                  </span>
                  <span>{item.postings_analysed} postings analysed</span>
                </div>
              </div>

              <Link
                to={`/analysis/${item.thread_id}`}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#E9E7F1] px-3.5 py-2 text-xs font-semibold text-[#5546C7] hover:bg-[#EFEDFA] shrink-0 self-start sm:self-center"
              >
                <span>{item.status === "completed" ? "View Brief" : "Resume"}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
