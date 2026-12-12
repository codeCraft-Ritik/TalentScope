import axios from "axios";
import type {
  AnalysisStartPayload,
  AnalysisStatusResponse,
  HealthResponse,
  HistoryItem,
  PostingsPageResponse,
  ReportResponse,
  SearchPlan,
  UserPreferences,
} from "../types/market";

const rawBase = import.meta.env.VITE_API_BASE_URL?.trim() || "";
const baseURL = rawBase.replace(/\/+$/, "");

export const apiClient = axios.create({
  baseURL,
  timeout: 60000,
  headers: {
    "Content-Type": "application/json",
  },
});

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (err.message) return err.message;
  }
  if (err instanceof Error) return err.message;
  return "Unexpected network error";
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/api/health");
  return data;
}

export async function fetchHistory(): Promise<HistoryItem[]> {
  const { data } = await apiClient.get<HistoryItem[]>("/api/history");
  return data;
}

export async function startAnalysis(payload: AnalysisStartPayload): Promise<AnalysisStatusResponse> {
  const { data } = await apiClient.post<AnalysisStatusResponse>("/api/analysis/start", payload);
  return data;
}

export async function fetchStatus(threadId: string): Promise<AnalysisStatusResponse> {
  const { data } = await apiClient.get<AnalysisStatusResponse>(`/api/analysis/${threadId}/status`);
  return data;
}

export async function submitClarification(
  threadId: string,
  answers: Record<string, string>
): Promise<AnalysisStatusResponse> {
  const { data } = await apiClient.post<AnalysisStatusResponse>(`/api/analysis/${threadId}/clarify`, {
    answers,
  });
  return data;
}

export async function approveSearchPlan(
  threadId: string,
  plan: Partial<SearchPlan> & { approved: boolean }
): Promise<AnalysisStatusResponse> {
  const { data } = await apiClient.post<AnalysisStatusResponse>(
    `/api/analysis/${threadId}/approve-plan`,
    plan
  );
  return data;
}

export async function fetchReport(threadId: string): Promise<ReportResponse> {
  const { data } = await apiClient.get<ReportResponse>(`/api/analysis/${threadId}/report`);
  return data;
}

export async function fetchPostings(
  threadId: string,
  params: {
    page?: number;
    page_size?: number;
    search?: string;
    work_mode?: string;
    has_salary?: boolean;
  }
): Promise<PostingsPageResponse> {
  const { data } = await apiClient.get<PostingsPageResponse>(`/api/analysis/${threadId}/postings`, {
    params,
  });
  return data;
}

export function getJsonExportUrl(threadId: string): string {
  return `${baseURL}/api/analysis/${threadId}/export/json`;
}

export function getMarkdownExportUrl(threadId: string): string {
  return `${baseURL}/api/analysis/${threadId}/export/markdown`;
}

export async function fetchPreferences(): Promise<UserPreferences> {
  const { data } = await apiClient.get<UserPreferences>("/api/preferences");
  return data;
}

export async function updatePreferences(prefs: Partial<UserPreferences>): Promise<UserPreferences> {
  const { data } = await apiClient.put<UserPreferences>("/api/preferences", prefs);
  return data;
}
