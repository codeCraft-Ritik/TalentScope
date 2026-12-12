import { useState, type FormEvent } from "react";
import { HelpCircle, Send, Sparkles } from "lucide-react";
import type { ClarificationQuestion } from "../types/market";

interface ClarificationPanelProps {
  role: string;
  location: string;
  questions: ClarificationQuestion[];
  isSubmitting: boolean;
  onSubmit: (answers: Record<string, string>) => Promise<void>;
}

export function ClarificationPanel({
  role,
  location,
  questions,
  isSubmitting,
  onSubmit,
}: ClarificationPanelProps) {
  const [answers, setAnswers] = useState<Record<string, string>>(() => {
    const initial: Record<string, string> = {};
    questions.forEach((q) => {
      initial[q.id] = "";
    });
    return initial;
  });

  const handleSelectOption = (questionId: string, option: string) => {
    setAnswers((prev) => ({ ...prev, [questionId]: option }));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await onSubmit(answers);
  };

  return (
    <section className="rounded-xl border border-[#5546C7]/30 bg-white p-6 shadow-sm">
      <div className="flex items-start gap-3 border-b border-[#E9E7F1] pb-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#EFEDFA] text-[#5546C7]">
          <HelpCircle className="h-5 w-5" />
        </div>
        <div>
          <span className="inline-flex items-center gap-1 rounded-full bg-[#EFEDFA] px-2.5 py-0.5 text-xs font-semibold text-[#5546C7]">
            <Sparkles className="h-3 w-3" />
            Step 2 · AI Clarification Pause
          </span>
          <h2 className="mt-1.5 text-lg font-semibold text-[#242238]">
            Clarification needed before drafting the search plan
          </h2>
          <p className="mt-1 text-sm text-[#77758B]">
            Current scope: <span className="font-semibold text-[#242238]">{role || "Unspecified role"}</span>
            {location ? (
              <>
                {" "}
                in <span className="font-semibold text-[#242238]">{location}</span>
              </>
            ) : null}
            . Answering below resumes the exact same LangGraph checkpoint via <code className="font-mono text-xs">Command(resume=...)</code>.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        {questions.map((q, index) => {
          const inputId = `clarify-${q.id}`;
          return (
            <div key={q.id} className="rounded-xl border border-[#E9E7F1] bg-[#F7F5FF]/70 p-4">
              <label htmlFor={inputId} className="block text-sm font-semibold text-[#242238]">
                {index + 1}. {q.question}
              </label>
              <p className="mt-1 text-xs text-[#77758B]">{q.reason}</p>

              {q.suggested_options.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {q.suggested_options.map((opt) => {
                    const selected = answers[q.id] === opt;
                    return (
                      <button
                        key={opt}
                        type="button"
                        onClick={() => handleSelectOption(q.id, opt)}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                          selected
                            ? "border-[#5546C7] bg-[#5546C7] text-white"
                            : "border-[#E9E7F1] bg-white text-[#242238] hover:border-[#5546C7]/40 hover:bg-[#EFEDFA]/50"
                        }`}
                      >
                        {opt}
                      </button>
                    );
                  })}
                </div>
              )}

              <input
                id={inputId}
                name={q.id}
                type="text"
                required
                value={answers[q.id] || ""}
                onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                placeholder="Type your response or select a suggested option..."
                className="mt-3 w-full rounded-lg border border-[#E9E7F1] bg-white px-3 py-2 text-sm text-[#242238] placeholder:text-[#77758B] focus:border-[#5546C7] focus:outline-none"
              />
            </div>
          );
        })}

        <div className="flex items-center justify-end gap-3 pt-2">
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex items-center gap-2 rounded-lg bg-[#5546C7] px-5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-[#40338F] disabled:opacity-60"
          >
            <Send className="h-4 w-4" />
            <span>{isSubmitting ? "Resuming Graph..." : "Submit & Resume Workflow"}</span>
          </button>
        </div>
      </form>
    </section>
  );
}
