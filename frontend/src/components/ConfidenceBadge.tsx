import type { ConfidenceTag, HiringOutlookLabel } from "../types/market";

export function ConfidenceBadge({ level }: { level: ConfidenceTag }) {
  const styles: Record<ConfidenceTag, string> = {
    HIGH: "bg-teal-50 text-[#17A897] border-teal-200",
    MEDIUM: "bg-amber-50 text-amber-700 border-amber-200",
    LOW: "bg-[#F7F5FF] text-[#77758B] border-[#E9E7F1]",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 text-xs font-semibold rounded-md border ${styles[level]}`}
    >
      {level}
    </span>
  );
}

export function OutlookBadge({ label }: { label: HiringOutlookLabel | string }) {
  const styles: Record<string, string> = {
    Favourable: "bg-teal-50 text-[#17A897] border-teal-200",
    Competitive: "bg-[#EFEDFA] text-[#5546C7] border-[#5546C7]/25",
    "Hard to fill": "bg-rose-50 text-rose-700 border-rose-200",
  };
  const cls = styles[label] || "bg-[#F7F5FF] text-[#77758B] border-[#E9E7F1]";
  return (
    <span className={`inline-flex items-center px-2.5 py-1 text-xs font-semibold rounded-md border ${cls}`}>
      {label}
    </span>
  );
}
