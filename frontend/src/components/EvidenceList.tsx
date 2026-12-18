import type { EvidenceCitation } from "../types/report";
import { detectLogLevel } from "./reportFormatters";

const LEVEL_COLOR: Record<string, string> = {
  ERROR: "text-red-400",
  WARNING: "text-amber-300",
  INFO: "text-cyan-primary",
};

interface EvidenceListProps {
  items: EvidenceCitation[];
  heading?: string;
}

export function EvidenceList({ items, heading }: EvidenceListProps) {
  if (items.length === 0) {
    return <p className="text-sm text-text-secondary">No direct log citations for this finding.</p>;
  }

  return (
    <div className="overflow-hidden rounded-md border border-border-subtle bg-terminal">
      <div className="flex items-center justify-between border-b border-border-subtle px-3 py-2 text-[11px] font-mono uppercase tracking-wider text-text-secondary">
        <span>{heading ?? `Log Evidence (${items.length})`}</span>
      </div>
      <div className="divide-y divide-border-subtle/70 p-2 font-mono text-xs">
        {items.map((ev, idx) => {
          const level = ev.severity?.toUpperCase() || detectLogLevel(ev.raw);
          const levelColor = level ? LEVEL_COLOR[level] ?? "text-text-secondary" : "text-text-secondary";
          return (
            <div
              key={`${ev.source_file}-${ev.line_number}-${idx}`}
              className="flex flex-col gap-1 px-2 py-2 sm:flex-row sm:items-baseline sm:gap-3"
            >
              <span className="shrink-0 tabular-nums text-cyan-primary">
                {ev.source_file}:{ev.line_number}
              </span>
              {level && (
                <span className={`shrink-0 font-semibold ${levelColor}`}>
                  {level}
                </span>
              )}
              <span className="min-w-0 break-words text-text-primary">{ev.raw}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
