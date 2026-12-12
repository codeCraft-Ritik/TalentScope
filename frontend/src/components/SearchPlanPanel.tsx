import { useState, type FormEvent } from "react";
import { CheckCircle2, Play, Sliders } from "lucide-react";
import type { SearchPlan } from "../types/market";

interface SearchPlanPanelProps {
  plan: SearchPlan;
  isSubmitting: boolean;
  onApprove: (updated: Partial<SearchPlan> & { approved: boolean }) => Promise<void>;
}

export function SearchPlanPanel({ plan, isSubmitting, onApprove }: SearchPlanPanelProps) {
  const [titlesText, setTitlesText] = useState(plan.title_variants.join(", "));
  const [location, setLocation] = useState(plan.location);
  const [countryCode, setCountryCode] = useState(plan.country_code);
  const [dateRangeDays, setDateRangeDays] = useState(plan.date_range_days);
  const [targetPostings, setTargetPostings] = useState(plan.target_postings);
  const [keywordsText, setKeywordsText] = useState(plan.keywords.join(", "));
  const [remoteOnly, setRemoteOnly] = useState(plan.remote_only);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const titleVariants = titlesText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const keywords = keywordsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    await onApprove({
      approved: true,
      title_variants: titleVariants.length > 0 ? titleVariants : plan.title_variants,
      location: location.trim(),
      country_code: countryCode.trim().toLowerCase() || plan.country_code,
      date_range_days: Number(dateRangeDays) || 30,
      target_postings: Number(targetPostings) || 100,
      keywords,
      remote_only: remoteOnly,
    });
  };

  return (
    <section className="rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm">
      <div className="flex items-start gap-3 border-b border-[#E9E7F1] pb-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#EFEDFA] text-[#5546C7]">
          <Sliders className="h-5 w-5" />
        </div>
        <div>
          <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-[#17A897]">
            <CheckCircle2 className="h-3 w-3" />
            Step 3 & 4 · Search Plan & Human Approval
          </span>
          <h2 className="mt-1.5 text-lg font-semibold text-[#242238]">
            Review and approve job search parameters
          </h2>
          <p className="mt-1 text-sm text-[#77758B]">
            {plan.rationale ||
              "Edit any parameters below before the agent queries live job APIs."}
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="plan-titles" className="block text-xs font-semibold text-[#242238]">
            Target Job Title Variants (comma-separated)
          </label>
          <input
            id="plan-titles"
            type="text"
            required
            value={titlesText}
            onChange={(e) => setTitlesText(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="plan-location" className="block text-xs font-semibold text-[#242238]">
            Location
          </label>
          <input
            id="plan-location"
            type="text"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="e.g. Bangalore or Austin, TX"
            className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="plan-country" className="block text-xs font-semibold text-[#242238]">
            Adzuna Country Code
          </label>
          <select
            id="plan-country"
            value={countryCode}
            onChange={(e) => setCountryCode(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
          >
            <option value="in">India (in)</option>
            <option value="us">United States (us)</option>
            <option value="gb">United Kingdom (gb)</option>
            <option value="ca">Canada (ca)</option>
            <option value="au">Australia (au)</option>
            <option value="de">Germany (de)</option>
            <option value="sg">Singapore (sg)</option>
          </select>
        </div>

        <div>
          <label htmlFor="plan-days" className="block text-xs font-semibold text-[#242238]">
            Posting Date Range (days)
          </label>
          <input
            id="plan-days"
            type="number"
            min={1}
            max={90}
            value={dateRangeDays}
            onChange={(e) => setDateRangeDays(Number(e.target.value))}
            className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="plan-target" className="block text-xs font-semibold text-[#242238]">
            Target Number of Postings
          </label>
          <input
            id="plan-target"
            type="number"
            min={10}
            max={500}
            step={10}
            value={targetPostings}
            onChange={(e) => setTargetPostings(Number(e.target.value))}
            className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
          />
        </div>

        <div className="sm:col-span-2">
          <label htmlFor="plan-keywords" className="block text-xs font-semibold text-[#242238]">
            Search Keywords (comma-separated)
          </label>
          <input
            id="plan-keywords"
            type="text"
            value={keywordsText}
            onChange={(e) => setKeywordsText(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm text-[#242238] focus:border-[#5546C7] focus:outline-none"
          />
        </div>

        <div className="sm:col-span-2 flex items-center gap-2 pt-1">
          <input
            id="plan-remote"
            type="checkbox"
            checked={remoteOnly}
            onChange={(e) => setRemoteOnly(e.target.checked)}
            className="h-4 w-4 rounded border-[#E9E7F1] accent-[#5546C7]"
          />
          <label htmlFor="plan-remote" className="text-sm text-[#242238]">
            Prioritize remote-only postings
          </label>
        </div>

        <div className="sm:col-span-2 flex justify-end border-t border-[#E9E7F1] pt-4">
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex items-center gap-2 rounded-lg bg-[#5546C7] px-5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-[#40338F] disabled:opacity-60"
          >
            <Play className="h-4 w-4" />
            <span>{isSubmitting ? "Starting Search..." : "Approve & Fetch Live Postings"}</span>
          </button>
        </div>
      </form>
    </section>
  );
}
