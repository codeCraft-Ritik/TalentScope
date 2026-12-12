import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { fetchHealth, fetchHistory, fetchReport, fetchStatus } from "../services/api";
import type {
  AnalysisStatusResponse,
  HealthResponse,
  HistoryItem,
  ReportResponse,
} from "../types/market";

interface ActiveSessionContextValue {
  health: HealthResponse | null;
  history: HistoryItem[];
  activeThreadId: string | null;
  activeStatus: AnalysisStatusResponse | null;
  activeReport: ReportResponse | null;
  loadingSession: boolean;
  workspaceName: string;
  setWorkspaceName: (name: string) => void;
  setActiveThreadId: (threadId: string | null) => void;
  refreshGlobal: () => Promise<void>;
  loadThreadReport: (threadId: string) => Promise<ReportResponse | null>;
}

const ActiveSessionContext = createContext<ActiveSessionContextValue | null>(null);

export function ActiveSessionProvider({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [activeStatus, setActiveStatus] = useState<AnalysisStatusResponse | null>(null);
  const [activeReport, setActiveReport] = useState<ReportResponse | null>(null);
  const [loadingSession, setLoadingSession] = useState(true);
  const [workspaceName, setWorkspaceName] = useState("Talent Acquisition · Global");

  const refreshGlobal = useCallback(async () => {
    try {
      const [h, hist] = await Promise.all([
        fetchHealth().catch(() => null),
        fetchHistory().catch(() => []),
      ]);
      setHealth(h);
      setHistory(hist);

      if (!activeThreadId && hist.length > 0) {
        const latestCompleted = hist.find((item) => item.status === "completed") || hist[0];
        setActiveThreadId(latestCompleted.thread_id);
      }
    } finally {
      setLoadingSession(false);
    }
  }, [activeThreadId]);

  const loadThreadReport = useCallback(async (threadId: string) => {
    if (!threadId) return null;
    try {
      const st = await fetchStatus(threadId);
      setActiveStatus(st);
      setActiveThreadId(threadId);
      if (st.has_report) {
        const rep = await fetchReport(threadId);
        setActiveReport(rep);
        return rep;
      }
      setActiveReport(null);
      return null;
    } catch {
      return null;
    }
  }, []);

  useEffect(() => {
    refreshGlobal();
  }, [refreshGlobal]);

  useEffect(() => {
    if (!activeThreadId) return;
    loadThreadReport(activeThreadId);
  }, [activeThreadId, loadThreadReport]);

  return (
    <ActiveSessionContext.Provider
      value={{
        health,
        history,
        activeThreadId,
        activeStatus,
        activeReport,
        loadingSession,
        workspaceName,
        setWorkspaceName,
        setActiveThreadId,
        refreshGlobal,
        loadThreadReport,
      }}
    >
      {children}
    </ActiveSessionContext.Provider>
  );
}

export function useActiveSession(): ActiveSessionContextValue {
  const ctx = useContext(ActiveSessionContext);
  if (!ctx) {
    throw new Error("useActiveSession must be used inside ActiveSessionProvider");
  }
  return ctx;
}
