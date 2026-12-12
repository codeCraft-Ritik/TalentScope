import { AlertTriangle, Bot, CheckCircle2, HelpCircle, ShieldCheck, Sparkles } from "lucide-react";
import type { AnalysisStatusResponse, MarketBrief } from "../types/market";

interface AIAssistantPanelProps {
  status: AnalysisStatusResponse;
  brief?: MarketBrief | null;
}

export function AIAssistantPanel({ status, brief }: AIAssistantPanelProps) {
  const messages: Array<{ title: string; body: string; tone: "lavender" | "teal" | "amber" }> = [];

  if (status.status === "awaiting_clarification") {
    messages.push({
      tone: "lavender",
      title: "Why I paused for clarification",
      body: `The request for "${status.role || "this role"}" in "${
        status.location || "this location"
      }" covers multiple disciplines or a broad region. Answering these ${
        status.clarification_questions.length
      } targeted question(s) prevents noisy job matching and skewed salary bands.`,
    });
  } else if (status.status === "awaiting_plan_approval" && status.search_plan) {
    messages.push({
      tone: "lavender",
      title: "Search plan ready for human approval",
      body:
        status.search_plan.rationale ||
        `I drafted queries for ${status.search_plan.title_variants.join(", ")} in ${
          status.search_plan.location
        }. Adjust title variants, date window, or target volume before I query live job APIs.`,
    });
  } else if (status.status === "running") {
    const latest = status.execution_logs[status.execution_logs.length - 1];
    messages.push({
      tone: "lavender",
      title: "Live LangGraph execution",
      body: latest
        ? `${latest.stage}: ${latest.message}`
        : `Running node "${status.current_stage}" for ${status.role}...`,
    });
  } else if (status.status === "failed") {
    messages.push({
      tone: "amber",
      title: "Workflow halted safely",
      body:
        status.errors[0] ||
        "External data retrieval encountered an unrecoverable error. No statistics were fabricated.",
    });
  } else if (status.status === "completed" && brief) {
    messages.push({
      tone: "teal",
      title: "Intelligence brief verified",
      body: brief.summary,
    });
    messages.push({
      tone: "lavender",
      title: `Outlook rationale (${brief.hiring_outlook.label})`,
      body: brief.hiring_outlook.one_line_reason,
    });
    if (brief.run_notes.data_limitations.length > 0) {
      messages.push({
        tone: "amber",
        title: "Data scope & limitations",
        body: brief.run_notes.data_limitations.join(" "),
      });
    }
  }

  return (
    <aside
      aria-label="TalentScope AI Assistant"
      className="rounded-xl border border-[#E9E7F1] bg-white p-5 shadow-sm"
    >
      <div className="flex items-center justify-between border-b border-[#E9E7F1] pb-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#EFEDFA] text-[#5546C7]">
            <Bot className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-[#242238]">TalentScope Assistant</h2>
            <p className="text-[11px] text-[#77758B]">Contextual LangGraph advisor</p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-[#EFEDFA] px-2 py-0.5 text-[11px] font-medium text-[#5546C7]">
          <Sparkles className="h-3 w-3" />
          HITL
        </span>
      </div>

      <div className="mt-4 space-y-3">
        {messages.map((msg, idx) => {
          const boxCls =
            msg.tone === "teal"
              ? "border-teal-200 bg-teal-50/70"
              : msg.tone === "amber"
              ? "border-amber-200 bg-amber-50/80"
              : "border-[#E9E7F1] bg-[#F7F5FF]";
          const icon =
            msg.tone === "teal" ? (
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#17A897]" />
            ) : msg.tone === "amber" ? (
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
            ) : status.status === "awaiting_clarification" ? (
              <HelpCircle className="h-4 w-4 shrink-0 text-[#5546C7]" />
            ) : (
              <ShieldCheck className="h-4 w-4 shrink-0 text-[#5546C7]" />
            );

          return (
            <div key={idx} className={`rounded-xl border p-3.5 ${boxCls}`}>
              <div className="flex items-center gap-2 text-xs font-semibold text-[#242238]">
                {icon}
                <span>{msg.title}</span>
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-[#242238]/85">{msg.body}</p>
            </div>
          );
        })}

        {status.warnings.length > 0 && status.status !== "completed" && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <span className="font-semibold">Notice:</span> {status.warnings[0]}
          </div>
        )}
      </div>

      <div className="mt-4 border-t border-[#E9E7F1] pt-3 text-[11px] text-[#77758B] flex items-center justify-between">
        <span>Thread checkpointed in MemorySaver</span>
        <span className="font-mono">{status.search_attempt > 0 ? `Pass #${status.search_attempt}` : "Init"}</span>
      </div>
    </aside>
  );
}
