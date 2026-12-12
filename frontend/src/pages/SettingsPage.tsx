import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, Database, Save } from "lucide-react";
import { useActiveSession } from "../hooks/useActiveSession";
import { fetchPreferences, updatePreferences } from "../services/api";
import type { UserPreferences } from "../types/market";

export function SettingsPage() {
  const { health } = useActiveSession();
  const [prefs, setPrefs] = useState<UserPreferences>({
    preferred_currency: "USD",
    preferred_country: "us",
    preferred_date_range_days: 30,
    preferred_target_postings: 100,
  });
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    fetchPreferences()
      .then(setPrefs)
      .catch(() => {});
  }, []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedNotice(false);
    try {
      const updated = await updatePreferences(prefs);
      setPrefs(updated);
      setSavedNotice(true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#242238]">Settings & Engine Preferences</h1>
        <p className="mt-1 text-sm text-[#77758B]">
          Defaults stored in LangGraph&apos;s <code className="font-mono text-xs">InMemoryStore</code> and applied across new analysis runs.
        </p>
      </div>

      <section className="rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 border-b border-[#E9E7F1] pb-3 text-sm font-semibold text-[#242238]">
          <Database className="h-4 w-4 text-[#5546C7]" />
          <h2>Backend Provider Diagnostics</h2>
        </div>
        <dl className="mt-4 grid grid-cols-1 gap-4 text-xs sm:grid-cols-3">
          <div className="rounded-lg bg-[#F7F5FF] p-3">
            <dt className="text-[#77758B]">LLM Provider</dt>
            <dd className="mt-1 font-semibold text-[#242238]">
              {health ? `${health.llm_provider} (${health.llm_model})` : "Checking..."}
            </dd>
          </div>
          <div className="rounded-lg bg-[#F7F5FF] p-3">
            <dt className="text-[#77758B]">LLM Credentials</dt>
            <dd className="mt-1 font-semibold text-[#17A897]">
              {health?.llm_configured ? "Configured" : "Deterministic Fallback"}
            </dd>
          </div>
          <div className="rounded-lg bg-[#F7F5FF] p-3">
            <dt className="text-[#77758B]">Jobs Data Provider</dt>
            <dd className="mt-1 font-semibold text-[#5546C7]">
              {health?.jobs_provider === "serpapi"
                ? "SerpApi (Google Jobs)"
                : health?.jobs_provider === "adzuna"
                ? "Adzuna Jobs API"
                : "Remotive Fallback"}
            </dd>
          </div>
        </dl>
      </section>

      <form onSubmit={handleSubmit} className="space-y-4 rounded-xl border border-[#E9E7F1] bg-white p-6 shadow-sm">
        <h2 className="text-sm font-semibold text-[#242238]">Default Scout Parameters</h2>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="set-currency" className="block text-xs font-semibold text-[#242238]">
              Preferred Currency
            </label>
            <select
              id="set-currency"
              value={prefs.preferred_currency}
              onChange={(e) => setPrefs((p) => ({ ...p, preferred_currency: e.target.value }))}
              className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm"
            >
              <option value="USD">USD ($)</option>
              <option value="INR">INR (₹)</option>
              <option value="GBP">GBP (£)</option>
              <option value="EUR">EUR (€)</option>
              <option value="CAD">CAD (C$)</option>
              <option value="AUD">AUD (A$)</option>
            </select>
          </div>

          <div>
            <label htmlFor="set-country" className="block text-xs font-semibold text-[#242238]">
              Preferred Adzuna Country
            </label>
            <select
              id="set-country"
              value={prefs.preferred_country}
              onChange={(e) => setPrefs((p) => ({ ...p, preferred_country: e.target.value }))}
              className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm"
            >
              <option value="us">United States (us)</option>
              <option value="in">India (in)</option>
              <option value="gb">United Kingdom (gb)</option>
              <option value="ca">Canada (ca)</option>
              <option value="au">Australia (au)</option>
            </select>
          </div>

          <div>
            <label htmlFor="set-days" className="block text-xs font-semibold text-[#242238]">
              Default Date Range (days)
            </label>
            <input
              id="set-days"
              type="number"
              min={1}
              max={90}
              value={prefs.preferred_date_range_days}
              onChange={(e) =>
                setPrefs((p) => ({ ...p, preferred_date_range_days: Number(e.target.value) }))
              }
              className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="set-target" className="block text-xs font-semibold text-[#242238]">
              Default Target Postings
            </label>
            <input
              id="set-target"
              type="number"
              min={10}
              max={500}
              step={10}
              value={prefs.preferred_target_postings}
              onChange={(e) =>
                setPrefs((p) => ({ ...p, preferred_target_postings: Number(e.target.value) }))
              }
              className="mt-1.5 w-full rounded-lg border border-[#E9E7F1] px-3 py-2 text-sm"
            />
          </div>
        </div>

        {savedNotice && (
          <div className="flex items-center gap-2 rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-xs font-medium text-[#17A897]">
            <CheckCircle2 className="h-4 w-4" />
            <span>Preferences saved to LangGraph Store.</span>
          </div>
        )}

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-[#5546C7] px-4 py-2 text-sm font-semibold text-white hover:bg-[#40338F] disabled:opacity-60"
          >
            <Save className="h-4 w-4" />
            <span>{saving ? "Saving..." : "Save Preferences"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
