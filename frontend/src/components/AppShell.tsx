import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Briefcase,
  ChevronDown,
  FileBarChart2,
  History,
  Home,
  LayoutDashboard,
  Menu,
  PlusCircle,
  Search,
  Settings,
  Sparkles,
  Wallet,
  X,
} from "lucide-react";
import { useActiveSession } from "../hooks/useActiveSession";
import { TalentScopeLogo } from "./TalentScopeLogo";

const WORKSPACES = [
  "Talent Acquisition · Global",
  "Enterprise Staffing · North America",
  "Tech Recruiting · APAC",
];

interface NavItem {
  label: string;
  to: string;
  icon: typeof Home;
  matchPrefixes?: string[];
}

export function AppShell({ children }: { children: ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { health, activeThreadId, workspaceName, setWorkspaceName } = useActiveSession();

  const [quickQuery, setQuickQuery] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const drawerRef = useRef<HTMLDialogElement>(null);

  const evidencePath = activeThreadId ? `/analysis/${activeThreadId}/evidence` : "/postings";
  const overviewPath = activeThreadId ? `/analysis/${activeThreadId}` : "/overview";

  const navItems: NavItem[] = [
    { label: "Home", to: "/", icon: Home },
    {
      label: "Market Overview",
      to: overviewPath,
      icon: LayoutDashboard,
      matchPrefixes: ["/overview", "/analysis/"],
    },
    { label: "New Market Analysis", to: "/new", icon: PlusCircle },
    { label: "Search History", to: "/history", icon: History },
    { label: "Job Postings", to: evidencePath, icon: Briefcase, matchPrefixes: ["/postings"] },
    { label: "Skills Intelligence", to: "/skills", icon: Sparkles },
    { label: "Salary Insights", to: "/salary", icon: Wallet },
    { label: "Reports", to: "/reports", icon: FileBarChart2 },
    { label: "Settings", to: "/settings", icon: Settings },
  ];

  const isNavActive = (item: NavItem) => {
    if (item.to === "/") return location.pathname === "/";
    if (location.pathname === item.to) return true;
    if (item.label === "Job Postings" && location.pathname.endsWith("/evidence")) return true;
    if (
      item.label === "Market Overview" &&
      location.pathname.startsWith("/analysis/") &&
      !location.pathname.endsWith("/evidence")
    ) {
      return true;
    }
    return item.matchPrefixes?.some((p) => p !== "/analysis/" && location.pathname.startsWith(p)) ?? false;
  };

  useEffect(() => {
    const dialog = drawerRef.current;
    if (!dialog) return;
    if (drawerOpen && !dialog.open) {
      dialog.showModal();
    } else if (!drawerOpen && dialog.open) {
      dialog.close();
    }
  }, [drawerOpen]);

  useEffect(() => {
    setDrawerOpen(false);
  }, [location.pathname]);

  const handleTopSearch = (e: FormEvent) => {
    e.preventDefault();
    const q = quickQuery.trim();
    if (!q) return;
    navigate(`/new?q=${encodeURIComponent(q)}`);
    setQuickQuery("");
  };

  const renderNavList = () => (
    <nav aria-label="Main navigation" className="flex-1 space-y-1 px-3 py-4">
      {navItems.map((item) => {
        const Icon = item.icon;
        const active = isNavActive(item);
        return (
          <Link
            key={item.label}
            to={item.to}
            aria-current={active ? "page" : undefined}
            className={`group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
              active
                ? "bg-[#EFEDFA] text-[#5546C7]"
                : "text-[#77758B] hover:bg-[#F7F5FF] hover:text-[#242238]"
            }`}
          >
            {active && (
              <span
                aria-hidden="true"
                className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r bg-[#5546C7]"
              />
            )}
            <Icon
              className={`h-4 w-4 shrink-0 ${
                active ? "text-[#5546C7]" : "text-[#77758B] group-hover:text-[#5546C7]"
              }`}
            />
            <span className="truncate">{item.label}</span>
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen bg-[#F7F5FF] text-[#242238] flex">
      {/* Desktop Left Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r border-[#E9E7F1] bg-white">
        <div className="flex h-16 items-center border-b border-[#E9E7F1] px-5">
          <Link to="/" className="focus-visible:outline-none">
            <TalentScopeLogo />
          </Link>
        </div>

        {renderNavList()}

        {/* Sidebar Bottom Status Card */}
        <div className="m-3 rounded-xl border border-[#E9E7F1] bg-[#F7F5FF] p-3.5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#242238]">Engine Status</span>
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${
                health?.serpapi_configured || health?.adzuna_configured
                  ? "bg-teal-50 text-[#17A897]"
                  : "bg-[#EFEDFA] text-[#5546C7]"
              }`}
            >
              <BarChart3 className="h-3 w-3" />
              {health?.jobs_provider === "serpapi"
                ? "Google Jobs Live"
                : health?.jobs_provider === "adzuna"
                ? "Adzuna Live"
                : "Fallback Ready"}
            </span>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-[#77758B]">
            LangGraph StateGraph · {health?.llm_configured ? `${health.llm_provider} active` : "Deterministic mode"}
          </p>
        </div>
      </aside>

      {/* Mobile Navigation Drawer (<dialog>) */}
      <dialog
        ref={drawerRef}
        className="nav-drawer lg:hidden"
        aria-label="Navigation menu"
        onCancel={(e) => {
          e.preventDefault();
          setDrawerOpen(false);
        }}
        onClick={(e) => {
          if (e.target === drawerRef.current) setDrawerOpen(false);
        }}
      >
        <div className="flex h-full w-72 max-w-[85vw] flex-col border-r border-[#E9E7F1] bg-white shadow-xl">
          <div className="flex h-16 items-center justify-between border-b border-[#E9E7F1] px-4">
            <TalentScopeLogo />
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              aria-label="Close menu"
              className="rounded-lg p-1.5 text-[#77758B] hover:bg-[#F7F5FF] hover:text-[#242238]"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
          {renderNavList()}
        </div>
      </dialog>

      {/* Main Content Column */}
      <div className="flex flex-1 flex-col lg:pl-64 min-w-0">
        {/* Top Header Bar */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-[#E9E7F1] bg-white/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={drawerOpen}
              className="rounded-lg border border-[#E9E7F1] p-2 text-[#242238] hover:bg-[#F7F5FF] lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>

            {/* Workspace Selector */}
            <div className="relative hidden sm:block">
              <label htmlFor="workspace-select" className="sr-only">
                Active workspace
              </label>
              <select
                id="workspace-select"
                value={workspaceName}
                onChange={(e) => setWorkspaceName(e.target.value)}
                className="appearance-none rounded-lg border border-[#E9E7F1] bg-[#F7F5FF] py-1.5 pl-3 pr-8 text-xs font-medium text-[#242238] hover:border-[#5546C7]/40 focus:border-[#5546C7] focus:outline-none"
              >
                {WORKSPACES.map((ws) => (
                  <option key={ws} value={ws}>
                    {ws}
                  </option>
                ))}
              </select>
              <ChevronDown
                aria-hidden="true"
                className="pointer-events-none absolute right-2.5 top-2 h-3.5 w-3.5 text-[#77758B]"
              />
            </div>
          </div>

          {/* Search Input */}
          <form onSubmit={handleTopSearch} className="hidden md:flex flex-1 max-w-md ml-auto">
            <label htmlFor="topbar-search" className="sr-only">
              Quick market search
            </label>
            <div className="relative w-full">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#77758B]" />
              <input
                id="topbar-search"
                type="search"
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                placeholder="Ask e.g. Senior Data Analysts in Bangalore..."
                className="w-full rounded-lg border border-[#E9E7F1] bg-[#F7F5FF] py-2 pl-9 pr-3 text-xs text-[#242238] placeholder:text-[#77758B] focus:border-[#5546C7] focus:bg-white focus:outline-none"
              />
            </div>
          </form>
        </header>

        {/* Page Body */}
        <main className="mx-auto w-full max-w-[1320px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
