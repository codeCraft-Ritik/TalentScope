import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { ActiveSessionProvider } from "../hooks/useActiveSession";
import { LandingPage } from "../pages/LandingPage";
import { NewAnalysisPage } from "../pages/NewAnalysisPage";
import { AnalysisWorkspacePage } from "../pages/AnalysisWorkspacePage";
import { JobEvidencePage } from "../pages/JobEvidencePage";
import * as api from "../services/api";
import type { AnalysisStatusResponse, PostingsPageResponse, ReportResponse } from "../types/market";

vi.mock("../services/api", async () => {
  const actual = await vi.importActual<typeof import("../services/api")>("../services/api");
  return {
    ...actual,
    fetchHealth: vi.fn(),
    fetchHistory: vi.fn(),
    startAnalysis: vi.fn(),
    fetchStatus: vi.fn(),
    submitClarification: vi.fn(),
    approveSearchPlan: vi.fn(),
    fetchReport: vi.fn(),
    fetchPostings: vi.fn(),
  };
});

const mockBriefReport: ReportResponse = {
  thread_id: "scout-123",
  markdown: "# Talent Market Brief: Data Analyst — Bangalore",
  brief: {
    thread_id: "scout-123",
    generated_at: "2026-12-12T00:00:00Z",
    role: "Data Analyst",
    location: "Bangalore",
    summary: "Strong hiring demand for Data Analysts across 18 employers in Bangalore.",
    insights: [
      {
        finding: "SQL is requested in 85% of postings.",
        confidence: "HIGH",
        supporting_postings: 34,
        evidence: "34 of 40 postings mention SQL.",
        caveat: "Sample reflects Adzuna postings only.",
      },
    ],
    recommendations: {
      suggested_job_title: "Data Analyst",
      recommended_salary_band: "1,200,000 - 1,800,000 INR / year",
      top_skills_to_highlight: ["SQL", "Python", "Tableau"],
      reasoning: "Matches top 3 recurring requirements.",
    },
    hiring_outlook: {
      label: "Competitive",
      one_line_reason: "Active competition across 18 employers.",
    },
    demand_metrics: {
      total_fetched: 45,
      duplicates_removed: 5,
      total_relevant: 40,
      unique_employers: 18,
      top_employers: [{ employer: "Flipkart", posting_count: 6, share_pct: 15 }],
      top_3_concentration_pct: 32.5,
      recency_buckets: [{ label: "2-7 days", count: 25, share_pct: 62.5 }],
      daily_trend: [],
      work_mode_breakdown: { hybrid: 20, onsite: 15, remote: 5 },
      sample_note: "Collected sample only.",
    },
    salary_metrics: {
      target_currency: "INR",
      period: "annual",
      disclosed_count: 16,
      disclosure_rate_pct: 40,
      predicted_excluded_count: 2,
      min_salary: 900000,
      max_salary: 2400000,
      median_salary: 1500000,
      p25_salary: 1200000,
      p75_salary: 1800000,
      middle_50_range: [1200000, 1800000],
      distribution_buckets: [{ range: "1.2M - 1.8M", count: 10 }],
      conversion_assumptions: ["Standardized to annual INR."],
      has_sufficient_data: true,
    },
    top_skills: [{ skill: "SQL", category: "Data & Databases", posting_count: 34, percentage: 85 }],
    run_notes: {
      original_request: "Find Data Analyst jobs in Bangalore.",
      clarification_questions: [],
      clarification_answers: {},
      search_plan: {},
      search_modifications: [],
      postings_fetched: 45,
      duplicates_removed: 5,
      relevant_postings_analysed: 40,
      search_attempts: 1,
      data_sources: ["adzuna"],
      assumptions: [],
      data_limitations: ["Sample only."],
      errors: [],
      warnings: [],
    },
    confidence_thresholds: {},
  },
};

describe("TalentScope AI Frontend", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.fetchHealth).mockResolvedValue({
      status: "ok",
      llm_provider: "gemini",
      llm_model: "gemini-3.5-flash-lite",
      llm_configured: true,
      jobs_provider: "serpapi",
      serpapi_configured: true,
      adzuna_configured: false,
      public_fallback_enabled: true,
      total_analyses_completed: 0,
      total_jobs_analysed: 0,
    });
    vi.mocked(api.fetchHistory).mockResolvedValue([]);
  });

  it("renders TalentScope hero and validates New Analysis form", async () => {
    const mockStatus: AnalysisStatusResponse = {
      thread_id: "scout-123",
      status: "awaiting_plan_approval",
      current_stage: "Waiting for search plan approval",
      role: "Data Analyst",
      location: "Bangalore",
      clarification_questions: [],
      search_plan: {
        title_variants: ["Data Analyst"],
        location: "Bangalore",
        country_code: "in",
        date_range_days: 30,
        target_postings: 100,
        keywords: ["Data", "Analyst"],
        remote_only: false,
        rationale: "Focused Bangalore search",
      },
      execution_logs: [],
      warnings: [],
      errors: [],
      postings_count: 0,
      search_attempt: 1,
      has_report: false,
    };
    vi.mocked(api.startAnalysis).mockResolvedValueOnce(mockStatus);
    vi.mocked(api.fetchStatus).mockResolvedValue(mockStatus);

    render(
      <MemoryRouter initialEntries={["/"]}>
        <ActiveSessionProvider>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/new" element={<NewAnalysisPage />} />
            <Route path="/analysis/:threadId" element={<AnalysisWorkspacePage />} />
          </Routes>
        </ActiveSessionProvider>
      </MemoryRouter>
    );

    expect(
      await screen.findByText(/Understand your talent market before you hire\./i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Demonstration Data/i)).toBeInTheDocument();

    // Navigate via Start Market Analysis CTA (empty input routes to /new)
    fireEvent.click(screen.getByRole("button", { name: /Start Market Analysis/i }));
    expect(await screen.findByText(/New Talent Market Analysis/i)).toBeInTheDocument();

    // Empty submit triggers validation message
    fireEvent.click(screen.getByRole("button", { name: /Launch Market Analysis/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/enter a natural-language/i);

    // Apply preset & submit
    fireEvent.click(screen.getByText(/Clear Request: Data Analyst, Bangalore/i));
    fireEvent.click(screen.getByRole("button", { name: /Launch Market Analysis/i }));

    await waitFor(() => expect(api.startAnalysis).toHaveBeenCalledTimes(1));
    expect(await screen.findByText(/Review and approve job search parameters/i)).toBeInTheDocument();
  });

  it("handles 7-step HITL clarification, plan approval, assistant, report, and sortable evidence", async () => {
    const clarifyStatus: AnalysisStatusResponse = {
      thread_id: "scout-ambig",
      status: "awaiting_clarification",
      current_stage: "Waiting for clarification",
      role: "Engineer",
      location: "Texas",
      clarification_questions: [
        {
          id: "role_discipline",
          question: "Which engineering discipline?",
          reason: "Broad role",
          suggested_options: ["Software Engineer", "Civil Engineer"],
        },
      ],
      search_plan: null,
      execution_logs: [],
      warnings: [],
      errors: [],
      postings_count: 0,
      search_attempt: 1,
      has_report: false,
    };

    const planStatus: AnalysisStatusResponse = {
      ...clarifyStatus,
      status: "awaiting_plan_approval",
      role: "Software Engineer",
      location: "Austin, TX",
      clarification_questions: [],
      search_plan: {
        title_variants: ["Software Engineer"],
        location: "Austin, TX",
        country_code: "us",
        date_range_days: 30,
        target_postings: 100,
        keywords: ["Software", "Engineer"],
        remote_only: false,
        rationale: "Austin search",
      },
    };

    const completedStatus: AnalysisStatusResponse = {
      ...planStatus,
      status: "completed",
      current_stage: "Completed",
      postings_count: 40,
      has_report: true,
    };

    const mockPostings: PostingsPageResponse = {
      thread_id: "scout-ambig",
      total: 2,
      page: 1,
      page_size: 20,
      items: [
        {
          job_id: "j-1",
          title: "Backend Software Engineer",
          normalized_title: "backend software engineer",
          employer: "Zeta Corp",
          location: "Austin, TX",
          country: "US",
          description: "Python and SQL.",
          url: "https://example.test/1",
          posted_at: "2026-12-10T00:00:00Z",
          posted_days_ago: 2,
          salary_min: 130000,
          salary_max: 160000,
          salary_currency: "USD",
          salary_period: "annual",
          salary_is_predicted: false,
          employment_type: "Full-time",
          work_mode: "hybrid",
          source: "adzuna",
          raw_category: "IT",
          relevance_score: 0.9,
        },
        {
          job_id: "j-2",
          title: "Frontend Engineer",
          normalized_title: "frontend engineer",
          employer: "Alpha Labs",
          location: "Austin, TX",
          country: "US",
          description: "React and TypeScript.",
          url: "https://example.test/2",
          posted_at: "2026-12-11T00:00:00Z",
          posted_days_ago: 1,
          salary_min: 115000,
          salary_max: 140000,
          salary_currency: "USD",
          salary_period: "annual",
          salary_is_predicted: false,
          employment_type: "Full-time",
          work_mode: "remote",
          source: "adzuna",
          raw_category: "IT",
          relevance_score: 0.85,
        },
      ],
    };

    vi.mocked(api.fetchStatus).mockResolvedValue(clarifyStatus);
    vi.mocked(api.submitClarification).mockResolvedValueOnce(planStatus);
    vi.mocked(api.approveSearchPlan).mockResolvedValueOnce(completedStatus);
    vi.mocked(api.fetchReport).mockResolvedValueOnce(mockBriefReport);
    vi.mocked(api.fetchPostings).mockResolvedValueOnce(mockPostings);

    render(
      <MemoryRouter initialEntries={["/analysis/scout-ambig"]}>
        <ActiveSessionProvider>
          <Routes>
            <Route path="/analysis/:threadId" element={<AnalysisWorkspacePage />} />
            <Route path="/analysis/:threadId/evidence" element={<JobEvidencePage />} />
          </Routes>
        </ActiveSessionProvider>
      </MemoryRouter>
    );

    // Step 2: AI Clarification + Contextual Assistant
    expect(await screen.findByText(/Which engineering discipline\?/i)).toBeInTheDocument();
    expect(screen.getByText(/Why I paused for clarification/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Software Engineer" }));
    fireEvent.click(screen.getByRole("button", { name: /Submit & Resume Workflow/i }));

    // Step 3 & 4: Search Plan Approval
    expect(await screen.findByText(/Review and approve job search parameters/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Approve & Fetch Live Postings/i }));

    // Step 7: Final Intelligence Report + Inspect Evidence navigation
    expect(await screen.findByText(/Intelligence brief verified/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Markdown Brief/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /JSON/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: /Inspect 40 Postings/i }));
    expect(await screen.findByText(/Job Evidence Explorer/i)).toBeInTheDocument();
    expect(await screen.findByText("Backend Software Engineer")).toBeInTheDocument();

    // Sort by Company header button
    fireEvent.click(screen.getByRole("button", { name: /Company/i }));
    const companyTh = screen.getByRole("columnheader", { name: /Company/i });
    expect(companyTh).toHaveAttribute("aria-sort", "ascending");
  });
});
