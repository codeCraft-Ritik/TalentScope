import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, Sparkles } from "lucide-react";
import { useActiveSession } from "../hooks/useActiveSession";
import { extractErrorMessage, startAnalysis } from "../services/api";
import type { AnalysisStartPayload } from "../types/market";
import { WorkflowStepper } from "../components/WorkflowStepper";

const EXAMPLE_REQUESTS: Array<{
  label: string;
  description: string;
  payload: Partial<AnalysisStartPayload>;
}> = [
  {
    label: "Clear Request: Data Analyst, Bangalore",
    description: "Skips clarification pause and drafts a search plan directly.",
    payload: {
      natural_language_request: "Find Data Analyst jobs in Bangalore.",
      role: "Data Analyst",
      location: "Bangalore",
      currency: "INR",
      seniority: "",
      work_mode: "",
    },
  },
  {
    label: "Ambiguous Request: Engineer, Texas",
    description: "Triggers LangGraph AI Clarification pause to ask 1–3 targeted questions.",
    payload: {
      natural_language_request: "Find Engineer jobs in Texas.",
      role: "Engineer",
      location: "Texas",
      currency: "USD",
      seniority: "",
      work_mode: "",
    },
  },
];

export function NewAnalysisPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { refreshGlobal } = useActiveSession();

  const [naturalRequest, setNaturalRequest] = useState("");
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [seniority, setSeniority] = useState("");
  const [experience, setExperience] = useState("");
  const [employmentType, setEmploymentType] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [currency, setCurrency] = useState("");
  const [additionalRequirements, setAdditionalRequirements] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const q = searchParams.get("q");
    if (q) setNaturalRequest(q);
  }, [searchParams]);

  const applyPreset = (preset: Partial<AnalysisStartPayload>) => {
    setNaturalRequest(preset.natural_language_request || "");
    setRole(preset.role || "");
    setLocation(preset.location || "");
    setCurrency(preset.currency || "");
    setSeniority(preset.seniority || "");
    setWorkMode(preset.work_mode || "");
    setError("");
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!naturalRequest.trim() && !role.trim()) {
      setError("Enter a natural-language hiring request or a target job role.");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      const status = await startAnalysis({
        natural_language_request: naturalRequest.trim(),
        role: role.trim(),
        location: location.trim(),
        seniority: seniority.trim(),
        experience: experience.trim(),
        employment_type: employmentType.trim(),
        work_mode: workMode.trim(),
        currency: currency.trim(),
        additional_requirements: additionalRequirements.trim(),
      });
      await refreshGlobal();
      navigate(`/analysis/${status.thread_id}`);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#242238]">
          New Talent Market Analysis
        </h1>
        <p className="mt-1 text-sm text-[#77758B]">
          Start Step 1 of the LangGraph workflow. Describe a client hiring need or use structured inputs.
        </p>
      </div>

      <WorkflowStepper activeStep={1} />

      <div className="mx-auto max-w-3xl space-y-5">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {EXAMPLE_REQUESTS.map((ex) => (
            <button
              key={ex.label}
              type="button"
              onClick={() => applyPreset(ex.payload)}
              className="rounded-xl border border-[#E9E7F1] bg-white p-4 text-left shadow-sm transition-colors hover:border-[#5546C7]/50 hover:bg-[#F7F5FF]"
            >
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#5546C7]">
                <Sparkles className="h-3.5 w-3.5" />
                <span>{ex.label}</span>
              </div>
              <p className="mt-1 text-xs text-[#77758B]">{ex.description}</p>
            </button>
          ))}
        </div>

        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm"
          noValidate
        >
          <div>
            <label htmlFor="nl-request" className="block text-sm font-semibold text-[#242238]">
              Natural-language hiring request
            </label>
            <p className="mt-0.5 text-xs text-[#77758B]">
              Example: &ldquo;Find Senior Data Analysts in Bangalore with 3–5 years of experience.&rdquo;
            </p>
            <textarea
              id="nl-request"
              name="natural_language_request"
              rows={2}
              value={naturalRequest}
              onChange={(e) => setNaturalRequest(e.target.value)}
              placeholder="Describe the role, location, and hiring context..."
              className="mt-2 w-full rounded-lg border border-[#E9E7F1] bg-[#F7F5FF]/60 px-3 py-2 text-sm text-[#242238] placeholder:text-[#77758B] focus:border-[#5546C7] focus:bg-white focus:outline-none"
            />
          </div>

          <fieldset className="grid grid-cols-1 gap-4 border-t border-[#E9E7F1] pt-5 sm:grid-cols-2">
            <legend className="px-1 text-xs font-semibold text-[#77758B]">
              Structured parameters (optional if specified above)
            </legend>

            <div>
              <label htmlFor="req-role" className="block text-xs font-semibold text-[#242238]">
                Job Role / Title
              </label>
              <input
                id="req-role"
                name="role"
                type="text"
                value={role}
                onChange={(e) => setRole(e.target.value)}
                placeholder="e.g. Data Analyst"
                className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="req-location" className="block text-xs font-semibold text-[#242238]">
                Location
              </label>
              <input
                id="req-location"
                name="location"
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="e.g. Bangalore or Austin, TX"
                className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="req-seniority" className="block text-xs font-semibold text-[#242238]">
                Seniority
              </label>
              <select
                id="req-seniority"
                name="seniority"
                value={seniority}
                onChange={(e) => setSeniority(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
              >
                <option value="">Any / Unspecified</option>
                <option value="Junior">Junior / Entry</option>
                <option value="Mid-level">Mid-level</option>
                <option value="Senior">Senior</option>
                <option value="Lead">Lead / Staff</option>
              </select>
            </div>

            <div>
              <label htmlFor="req-experience" className="block text-xs font-semibold text-[#242238]">
                Experience Range
              </label>
              <input
                id="req-experience"
                name="experience"
                type="text"
                value={experience}
                onChange={(e) => setExperience(e.target.value)}
                placeholder="e.g. 3-5 years"
                className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="req-emp-type" className="block text-xs font-semibold text-[#242238]">
                Employment Type
              </label>
              <select
                id="req-emp-type"
                name="employment_type"
                value={employmentType}
                onChange={(e) => setEmploymentType(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
              >
                <option value="">Any</option>
                <option value="Full-time">Full-time</option>
                <option value="Contract">Contract</option>
                <option value="Part-time">Part-time</option>
              </select>
            </div>

            <div>
              <label htmlFor="req-work-mode" className="block text-xs font-semibold text-[#242238]">
                Work Mode
              </label>
              <select
                id="req-work-mode"
                name="work_mode"
                value={workMode}
                onChange={(e) => setWorkMode(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
              >
                <option value="">Any</option>
                <option value="Remote">Remote</option>
                <option value="Hybrid">Hybrid</option>
                <option value="On-site">On-site</option>
              </select>
            </div>

            <div>
              <label htmlFor="req-currency" className="block text-xs font-semibold text-[#242238]">
                Reporting Currency
              </label>
              <select
                id="req-currency"
                name="currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
              >
                <option value="">Auto (from location / Store preference)</option>
                <option value="USD">USD ($)</option>
                <option value="INR">INR (₹)</option>
                <option value="GBP">GBP (£)</option>
                <option value="EUR">EUR (€)</option>
                <option value="CAD">CAD (C$)</option>
                <option value="AUD">AUD (A$)</option>
              </select>
            </div>

            <div>
              <label htmlFor="req-extra" className="block text-xs font-semibold text-[#242238]">
                Additional Requirements
              </label>
              <input
                id="req-extra"
                name="additional_requirements"
                type="text"
                value={additionalRequirements}
                onChange={(e) => setAdditionalRequirements(e.target.value)}
                placeholder="e.g. Fintech domain, SQL + dbt"
                className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
              />
            </div>
          </fieldset>

          {error && (
            <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {error}
            </div>
          )}

          <div className="flex justify-end border-t border-[#E9E7F1] pt-4">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-lg bg-[#5546C7] px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#40338F] disabled:opacity-60"
            >
              <span>{submitting ? "Initializing Agent..." : "Launch Market Analysis"}</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
