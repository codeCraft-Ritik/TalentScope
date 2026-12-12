import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Search,
} from "lucide-react";
import { useActiveSession } from "../hooks/useActiveSession";
import { extractErrorMessage, fetchPostings } from "../services/api";
import type { JobPosting } from "../types/market";
import { formatCurrencyAmount, formatShortDate } from "../utils/formatters";

type SortKey = "title" | "employer" | "location" | "salary" | "posted";
type SortDir = "ascending" | "descending";

const textCollator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

export function JobEvidencePage() {
  const { threadId: paramThreadId } = useParams<{ threadId: string }>();
  const { activeThreadId } = useActiveSession();
  const threadId = paramThreadId || activeThreadId || "";

  const [items, setItems] = useState<JobPosting[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [search, setSearch] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [salaryOnly, setSalaryOnly] = useState(false);
  const [sortKey, setSortKey] = useState<SortKey>("posted");
  const [sortDir, setSortDir] = useState<SortDir>("ascending");
  const [sortAnnouncement, setSortAnnouncement] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!threadId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    fetchPostings(threadId, {
      page,
      page_size: pageSize,
      search: search.trim() || undefined,
      work_mode: workMode || undefined,
      has_salary: salaryOnly ? true : undefined,
    })
      .then((res) => {
        setItems(res.items);
        setTotal(res.total);
        setError("");
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [threadId, page, search, workMode, salaryOnly]);

  const sortedItems = useMemo(() => {
    const factor = sortDir === "ascending" ? 1 : -1;
    return [...items].sort((a, b) => {
      if (sortKey === "salary") {
        const av = a.salary_max ?? a.salary_min ?? -1;
        const bv = b.salary_max ?? b.salary_min ?? -1;
        return factor * (av - bv);
      }
      if (sortKey === "posted") {
        const av = a.posted_days_ago ?? 9999;
        const bv = b.posted_days_ago ?? 9999;
        return factor * (av - bv);
      }
      const fieldA = sortKey === "title" ? a.title : sortKey === "employer" ? a.employer : a.location;
      const fieldB = sortKey === "title" ? b.title : sortKey === "employer" ? b.employer : b.location;
      return factor * textCollator.compare(fieldA, fieldB);
    });
  }, [items, sortKey, sortDir]);

  const handleSort = (key: SortKey, label: string) => {
    const nextDir: SortDir =
      sortKey === key && sortDir === "ascending" ? "descending" : "ascending";
    setSortKey(key);
    setSortDir(nextDir);
    setSortAnnouncement(`Sorted by ${label}, ${nextDir}, ${sortedItems.length} rows`);
  };

  const renderSortIcon = (key: SortKey) => {
    if (sortKey !== key) return <ArrowUpDown aria-hidden="true" className="h-3.5 w-3.5 opacity-45" />;
    return sortDir === "ascending" ? (
      <ArrowUp aria-hidden="true" className="h-3.5 w-3.5 text-[#5546C7]" />
    ) : (
      <ArrowDown aria-hidden="true" className="h-3.5 w-3.5 text-[#5546C7]" />
    );
  };

  if (!threadId) {
    return (
      <div className="rounded-xl border border-[#E9E7F1] bg-white p-10 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-[#242238]">Job Evidence Explorer</h1>
        <p className="mt-2 text-sm text-[#77758B]">
          Run or select a market analysis first to inspect collected job postings.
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

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <Link
            to={`/analysis/${threadId}`}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#5546C7] hover:text-[#40338F]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Market Intelligence Brief</span>
          </Link>
          <h1 id="evidence-table-heading" className="mt-1 text-2xl font-bold text-[#242238]">
            Job Evidence Explorer ({total})
          </h1>
          <p className="text-xs text-[#77758B]">
            Verify every employer, salary, and skill finding directly against source postings.
          </p>
        </div>
      </div>

      {/* Filters */}
      <div role="search" className="grid grid-cols-1 gap-3 rounded-xl border border-[#E9E7F1] bg-white p-4 shadow-sm sm:grid-cols-4">
        <div className="relative sm:col-span-2">
          <label htmlFor="ev-search" className="sr-only">
            Filter job postings
          </label>
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#77758B]" />
          <input
            id="ev-search"
            type="search"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Filter by title, company, location, or skill..."
            className="w-full rounded-lg border border-[#E9E7F1] bg-[#F7F5FF]/50 py-2 pl-9 pr-3 text-sm text-[#242238] focus:border-[#5546C7] focus:bg-white focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="ev-mode" className="sr-only">
            Work mode
          </label>
          <select
            id="ev-mode"
            value={workMode}
            onChange={(e) => {
              setPage(1);
              setWorkMode(e.target.value);
            }}
            className="w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm text-[#242238]"
          >
            <option value="">All work modes</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">On-site</option>
            <option value="unspecified">Unspecified</option>
          </select>
        </div>

        <label className="flex items-center gap-2 text-sm font-medium text-[#242238]">
          <input
            type="checkbox"
            checked={salaryOnly}
            onChange={(e) => {
              setPage(1);
              setSalaryOnly(e.target.checked);
            }}
            className="h-4 w-4 rounded border-[#E9E7F1] accent-[#5546C7]"
          />
          <span>Disclosed salary only</span>
        </label>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {/* Single live status announcer for sorting */}
      <div role="status" className="sr-status">
        {sortAnnouncement}
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby="evidence-table-heading"
        className="evidence-table-wrapper rounded-xl border border-[#E9E7F1] bg-white shadow-sm"
      >
        <table className="evidence-table text-left text-sm">
          <caption className="sr-only">Collected job postings supporting this market brief</caption>
          <thead className="border-b border-[#E9E7F1] bg-[#F7F5FF] text-xs font-semibold text-[#242238]">
            <tr>
              <th scope="col" aria-sort={sortKey === "title" ? sortDir : undefined} className="p-0">
                <button
                  type="button"
                  aria-description="Sortable"
                  onClick={() => handleSort("title", "Job Title")}
                  className="flex w-full items-center gap-1.5 px-4 py-3 text-left hover:bg-[#EFEDFA]/70"
                >
                  <span>Job Title</span>
                  {renderSortIcon("title")}
                </button>
              </th>
              <th scope="col" aria-sort={sortKey === "employer" ? sortDir : undefined} className="p-0">
                <button
                  type="button"
                  aria-description="Sortable"
                  onClick={() => handleSort("employer", "Company")}
                  className="flex w-full items-center gap-1.5 px-4 py-3 text-left hover:bg-[#EFEDFA]/70"
                >
                  <span>Company</span>
                  {renderSortIcon("employer")}
                </button>
              </th>
              <th scope="col" aria-sort={sortKey === "location" ? sortDir : undefined} className="p-0">
                <button
                  type="button"
                  aria-description="Sortable"
                  onClick={() => handleSort("location", "Location")}
                  className="flex w-full items-center gap-1.5 px-4 py-3 text-left hover:bg-[#EFEDFA]/70"
                >
                  <span>Location</span>
                  {renderSortIcon("location")}
                </button>
              </th>
              <th scope="col" aria-sort={sortKey === "salary" ? sortDir : undefined} className="p-0">
                <button
                  type="button"
                  aria-description="Sortable"
                  onClick={() => handleSort("salary", "Salary")}
                  className="flex w-full items-center gap-1.5 px-4 py-3 text-left hover:bg-[#EFEDFA]/70"
                >
                  <span>Salary</span>
                  {renderSortIcon("salary")}
                </button>
              </th>
              <th scope="col" aria-sort={sortKey === "posted" ? sortDir : undefined} className="p-0">
                <button
                  type="button"
                  aria-description="Sortable"
                  onClick={() => handleSort("posted", "Date Posted")}
                  className="flex w-full items-center gap-1.5 px-4 py-3 text-left hover:bg-[#EFEDFA]/70"
                >
                  <span>Date Posted</span>
                  {renderSortIcon("posted")}
                </button>
              </th>
              <th scope="col" className="px-4 py-3">
                Source
              </th>
              <th scope="col" className="px-4 py-3">
                Original Job
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E9E7F1]">
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-[#77758B]">
                  Loading postings...
                </td>
              </tr>
            ) : sortedItems.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-[#77758B]">
                  No postings match the active filters.
                </td>
              </tr>
            ) : (
              sortedItems.map((p) => (
                <tr key={p.job_id} className="align-top hover:bg-[#F7F5FF]/50">
                  <th scope="row" className="px-4 py-3 font-semibold text-[#242238]">
                    <div>{p.title}</div>
                    <p className="mt-1 max-w-md text-xs font-normal text-[#77758B] line-clamp-2">
                      {p.description}
                    </p>
                  </th>
                  <td className="px-4 py-3 text-[#242238]">{p.employer}</td>
                  <td className="px-4 py-3 text-[#77758B]">
                    <div>{p.location || "Unspecified"}</div>
                    <span className="mt-1 inline-block rounded bg-[#EFEDFA] px-2 py-0.5 text-[11px] font-medium capitalize text-[#5546C7]">
                      {p.work_mode}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-[#242238]">
                    {p.salary_min || p.salary_max ? (
                      <div>
                        <div className="font-medium">
                          {formatCurrencyAmount(p.salary_min, p.salary_currency)}
                          {p.salary_max && p.salary_max !== p.salary_min
                            ? ` – ${formatCurrencyAmount(p.salary_max, p.salary_currency)}`
                            : ""}
                        </div>
                        <div className="text-[11px] text-[#77758B]">
                          {p.salary_period}
                          {p.salary_is_predicted ? " (predicted)" : ""}
                        </div>
                      </div>
                    ) : (
                      <span className="text-xs text-[#77758B]">Not disclosed</span>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs text-[#77758B]">
                    {p.posted_days_ago !== null
                      ? `${p.posted_days_ago}d ago`
                      : formatShortDate(p.posted_at)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs font-medium text-[#77758B]">
                    {p.source}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    {p.url ? (
                      <a
                        href={p.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-md border border-[#E9E7F1] px-2.5 py-1 text-xs font-semibold text-[#5546C7] hover:bg-[#EFEDFA]"
                      >
                        <span>View job</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : (
                      <span className="text-xs text-[#77758B]">Unavailable</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-[#77758B]">
        <span>
          Page {page} of {totalPages}
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="inline-flex items-center gap-1 rounded-lg border border-[#E9E7F1] bg-white px-3 py-1.5 font-medium text-[#242238] hover:bg-[#F7F5FF] disabled:opacity-50"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
            <span>Previous</span>
          </button>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            className="inline-flex items-center gap-1 rounded-lg border border-[#E9E7F1] bg-white px-3 py-1.5 font-medium text-[#242238] hover:bg-[#F7F5FF] disabled:opacity-50"
          >
            <span>Next</span>
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
