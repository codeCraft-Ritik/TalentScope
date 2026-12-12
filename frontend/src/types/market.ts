export type ConfidenceTag = "HIGH" | "MEDIUM" | "LOW";
export type HiringOutlookLabel = "Favourable" | "Competitive" | "Hard to fill";

export type AnalysisStatus =
  | "running"
  | "awaiting_clarification"
  | "awaiting_plan_approval"
  | "completed"
  | "failed";

export interface ClarificationQuestion {
  id: string;
  question: string;
  reason: string;
  suggested_options: string[];
}

export interface SearchPlan {
  title_variants: string[];
  location: string;
  country_code: string;
  date_range_days: number;
  target_postings: number;
  keywords: string[];
  remote_only: boolean;
  rationale: string;
}

export interface ExecutionEvent {
  timestamp: string;
  node: string;
  stage: string;
  message: string;
  level: "info" | "warning" | "error";
}

export interface AnalysisStatusResponse {
  thread_id: string;
  status: AnalysisStatus;
  current_stage: string;
  role: string;
  location: string;
  clarification_questions: ClarificationQuestion[];
  search_plan: SearchPlan | null;
  execution_logs: ExecutionEvent[];
  warnings: string[];
  errors: string[];
  postings_count: number;
  search_attempt: number;
  has_report: boolean;
}

export interface JobPosting {
  job_id: string;
  title: string;
  normalized_title: string;
  employer: string;
  location: string;
  country: string;
  description: string;
  url: string;
  posted_at: string | null;
  posted_days_ago: number | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  salary_period: "annual" | "monthly" | "daily" | "hourly" | "unknown";
  salary_is_predicted: boolean;
  employment_type: string;
  work_mode: "remote" | "hybrid" | "onsite" | "unspecified";
  source: string;
  raw_category: string;
  relevance_score: number;
}

export interface EmployerCount {
  employer: string;
  posting_count: number;
  share_pct: number;
}

export interface RecencyBucket {
  label: string;
  count: number;
  share_pct: number;
}

export interface DateTrendPoint {
  date: string;
  count: number;
}

export interface DemandMetrics {
  total_fetched: number;
  duplicates_removed: number;
  total_relevant: number;
  unique_employers: number;
  top_employers: EmployerCount[];
  top_3_concentration_pct: number;
  recency_buckets: RecencyBucket[];
  daily_trend: DateTrendPoint[];
  work_mode_breakdown: Record<string, number>;
  sample_note: string;
}

export interface SalaryBucket {
  range: string;
  min?: number;
  max?: number;
  count: number;
}

export interface SalaryMetrics {
  target_currency: string;
  period: "annual";
  disclosed_count: number;
  disclosure_rate_pct: number;
  predicted_excluded_count: number;
  min_salary: number | null;
  max_salary: number | null;
  median_salary: number | null;
  p25_salary: number | null;
  p75_salary: number | null;
  middle_50_range: [number, number] | null;
  distribution_buckets: SalaryBucket[];
  conversion_assumptions: string[];
  has_sufficient_data: boolean;
}

export interface SkillStat {
  skill: string;
  category: string;
  posting_count: number;
  percentage: number;
}

export interface MarketInsight {
  finding: string;
  confidence: ConfidenceTag;
  supporting_postings: number;
  evidence: string;
  caveat: string;
}

export interface MarketRecommendation {
  suggested_job_title: string;
  recommended_salary_band: string;
  top_skills_to_highlight: string[];
  reasoning: string;
}

export interface HiringOutlook {
  label: HiringOutlookLabel;
  one_line_reason: string;
}

export interface RunNotes {
  original_request: string;
  clarification_questions: string[];
  clarification_answers: Record<string, string>;
  search_plan: Record<string, unknown>;
  search_modifications: string[];
  postings_fetched: number;
  duplicates_removed: number;
  relevant_postings_analysed: number;
  search_attempts: number;
  data_sources: string[];
  assumptions: string[];
  data_limitations: string[];
  errors: string[];
  warnings: string[];
}

export interface MarketBrief {
  thread_id: string;
  generated_at: string;
  role: string;
  location: string;
  summary: string;
  insights: MarketInsight[];
  recommendations: MarketRecommendation;
  hiring_outlook: HiringOutlook;
  demand_metrics: DemandMetrics;
  salary_metrics: SalaryMetrics;
  top_skills: SkillStat[];
  run_notes: RunNotes;
  confidence_thresholds: Record<string, string>;
}

export interface ReportResponse {
  thread_id: string;
  brief: MarketBrief;
  markdown: string;
}

export interface PostingsPageResponse {
  thread_id: string;
  total: number;
  page: number;
  page_size: number;
  items: JobPosting[];
}

export interface HistoryItem {
  thread_id: string;
  role: string;
  location: string;
  status: string;
  created_at: string;
  postings_analysed: number;
  hiring_outlook: string | null;
  summary: string | null;
}

export interface HealthResponse {
  status: string;
  llm_provider: string;
  llm_model: string;
  llm_configured: boolean;
  jobs_provider: string;
  serpapi_configured: boolean;
  adzuna_configured: boolean;
  public_fallback_enabled: boolean;
  total_analyses_completed: number;
  total_jobs_analysed: number;
}

export interface UserPreferences {
  preferred_currency: string;
  preferred_country: string;
  preferred_date_range_days: number;
  preferred_target_postings: number;
}

export interface AnalysisStartPayload {
  natural_language_request: string;
  role: string;
  location: string;
  seniority: string;
  experience: string;
  employment_type: string;
  work_mode: string;
  currency: string;
  additional_requirements: string;
}
