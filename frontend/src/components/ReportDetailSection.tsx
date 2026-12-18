import { useEffect, useRef } from "react";
import type { InvestigationReport } from "../types/report";
import { EvidenceList } from "./EvidenceList";
import { CloseIcon } from "./Icons";
import { highlightTimestamps } from "./reportFormatters";
import { StatusBadge } from "./StatusBadge";

export type DetailSelection =
  | { type: "finding"; index: number }
  | { type: "observations" }
  | { type: "limitations" }
  | { type: "action"; group: "short" | "long"; index: number }
  | null;

interface Props {
  report: InvestigationReport;
  selection: DetailSelection;
  onClose: () => void;
}

export function ReportDetailSection({ report, selection, onClose }: Props) {
  const containerRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (selection && containerRef.current) {
      containerRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [selection]);

  if (!selection) return null;

  const selectedFinding =
    selection.type === "finding" ? report.root_cause_findings[selection.index] : null;
  const selectedAction =
    selection.type === "action"
      ? (selection.group === "short" ? report.short_term_actions : report.long_term_actions)[selection.index]
      : null;

  const titleMap = {
    finding:
      selection.type === "finding" && selectedFinding
        ? `Finding #${selection.index + 1} Evidence (${selectedFinding.supporting_evidence.length} Lines)`
        : "Finding Evidence",
    observations: `All Initial Observations (${report.initial_observations.length})`,
    limitations: `Limitations & Uncertainties (${report.limitations.length})`,
    action: selection.type === "action" ? `${selection.group === "short" ? "Short-Term" : "Long-Term"} Action Detail` : "",
  };

  return (
    <section
      ref={containerRef}
      aria-label={titleMap[selection.type]}
      className="rounded-lg border border-border-subtle border-t-2 border-t-cyan-primary bg-midnight-surface p-5"
    >
      <div className="mb-4 flex items-center justify-between gap-4 border-b border-border-subtle pb-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-cyan-primary">
          {titleMap[selection.type]}
        </h2>
        <button
          type="button"
          onClick={onClose}
          className="inline-flex items-center gap-1.5 rounded border border-border-subtle bg-midnight px-2.5 py-1 text-xs font-medium text-text-secondary transition-colors hover:bg-surface-hover hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
        >
          <span>Close</span>
          <CloseIcon className="h-3.5 w-3.5" />
        </button>
      </div>

      {selection.type === "finding" && selectedFinding && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <StatusBadge value={selectedFinding.status} />
            <h3 className="text-sm font-semibold text-text-primary">{selectedFinding.hypothesis}</h3>
          </div>
          <p className="text-sm leading-relaxed text-text-secondary">{selectedFinding.explanation}</p>
          <EvidenceList items={selectedFinding.supporting_evidence} />
        </div>
      )}

      {selection.type === "observations" && (
        <ol className="space-y-3 border-l border-border-subtle pl-4">
          {report.initial_observations.map((obs, i) => (
            <li key={i} className="flex items-start gap-2.5 text-sm leading-relaxed text-text-primary">
              <span className="mt-1 text-xs font-mono tabular-nums text-cyan-primary">{String(i + 1).padStart(2, "0")}.</span>
              <span>{highlightTimestamps(obs)}</span>
            </li>
          ))}
        </ol>
      )}

      {selection.type === "limitations" && (
        <ul className="grid list-disc gap-x-8 gap-y-2 pl-5 text-sm text-amber-200 md:grid-cols-2">
          {report.limitations.map((lim, i) => (
            <li key={i}>{highlightTimestamps(lim)}</li>
          ))}
        </ul>
      )}

      {selection.type === "action" && selectedAction && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2.5">
            {selectedAction.priority && <StatusBadge value={selectedAction.priority} />}
            <h3 className="text-base font-semibold text-text-primary">{selectedAction.action}</h3>
          </div>
          <p className="text-sm leading-relaxed text-text-secondary">{selectedAction.reason}</p>
          {selectedAction.prerequisites && selectedAction.prerequisites.length > 0 && (
            <div className="flex flex-wrap gap-2 pt-1">
              {selectedAction.prerequisites.map((pre) => (
                <span key={pre} className="rounded border border-border-subtle bg-midnight px-2.5 py-0.5 text-xs text-text-secondary">
                  {pre}
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
