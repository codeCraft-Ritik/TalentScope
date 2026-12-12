interface TalentScopeLogoProps {
  compact?: boolean;
}

export function TalentScopeLogo({ compact = false }: TalentScopeLogoProps) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#5546C7] text-white shadow-sm">
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
        >
          <circle cx="11" cy="11" r="6.5" stroke="currentColor" strokeWidth="2" />
          <path
            d="M11 7.5V11L13.5 12.5"
            stroke="#17A897"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <path
            d="M16 16L20.5 20.5"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="flex items-center gap-1.5">
            <span className="text-sm font-bold tracking-tight text-[#242238]">
              TalentScope
            </span>
            <span className="rounded bg-[#EFEDFA] px-1.5 py-0.5 text-[10px] font-semibold text-[#5546C7]">
              AI
            </span>
          </div>
          <p className="text-[11px] font-medium text-[#77758B]">
            Know the Market. Hire Smarter.
          </p>
        </div>
      )}
    </div>
  );
}
