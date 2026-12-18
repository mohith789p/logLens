import { useState } from "react";
import type { InvestigationReport } from "../types/report";
import { ReportActionsPanel } from "./ReportActionsPanel";
import { ReportDetailSection, type DetailSelection } from "./ReportDetailSection";
import { extractPeakSaturation, highlightTimestamps } from "./reportFormatters";
import { StatusBadge } from "./StatusBadge";

export function ReportView({ report }: { report: InvestigationReport }) {
  const [detail, setDetail] = useState<DetailSelection>(null);
  const peakSaturation = extractPeakSaturation(report);

  const isSelected = (candidate: Exclude<DetailSelection, null>) =>
    JSON.stringify(detail) === JSON.stringify(candidate);

  function toggleDetail(next: Exclude<DetailSelection, null>) {
    setDetail((prev) => (JSON.stringify(prev) === JSON.stringify(next) ? null : next));
  }

  const triggerClass = (active: boolean) =>
    `inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary ${
      active
        ? "border-cyan-primary bg-cyan-primary text-midnight"
        : "border-border-subtle bg-midnight text-cyan-primary hover:bg-surface-hover"
    }`;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-lg border border-border-subtle bg-midnight-surface p-4">
          <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-text-secondary">Severity</div>
          <StatusBadge value={report.severity} />
        </div>
        <div className="rounded-lg border border-border-subtle bg-midnight-surface p-4">
          <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-text-secondary">Category</div>
          <span className="font-mono text-sm font-semibold text-text-primary">{report.incident_category}</span>
        </div>
        <div className="rounded-lg border border-border-subtle bg-midnight-surface p-4">
          <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-text-secondary">Confidence</div>
          <StatusBadge value={report.confidence} />
        </div>
        <div className="rounded-lg border border-border-subtle bg-midnight-surface p-4">
          <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-text-secondary">Peak Saturation</div>
          <span className="text-sm font-semibold tabular-nums text-text-primary">{peakSaturation}</span>
        </div>
      </div>

      <section className="rounded-lg border border-border-subtle bg-midnight-surface p-5">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-cyan-primary">Executive Summary</h2>
        <p className="text-sm leading-relaxed text-text-primary">{report.summary}</p>
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="flex flex-col justify-between rounded-lg border border-border-subtle bg-midnight-surface p-5">
          <div className="space-y-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-cyan-primary">
              Root Cause Findings ({report.root_cause_findings.length})
            </h2>
            <div className="space-y-3">
              {report.root_cause_findings.map((finding, idx) => {
                const active = isSelected({ type: "finding", index: idx });
                return (
                  <article key={idx} className="space-y-2 rounded-md border border-border-subtle bg-midnight/70 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <StatusBadge value={finding.status} />
                      <button
                        type="button"
                        aria-expanded={active}
                        onClick={() => toggleDetail({ type: "finding", index: idx })}
                        className={triggerClass(active)}
                      >
                        {active ? "Hide Evidence" : `Evidence (${finding.supporting_evidence.length})`}
                      </button>
                    </div>
                    <h3 className="text-sm font-semibold text-text-primary">{finding.hypothesis}</h3>
                    <p className="text-xs leading-relaxed text-text-secondary">{finding.explanation}</p>
                  </article>
                );
              })}
            </div>
            {report.initial_observations.length > 0 && (
              <ul className="space-y-2 border-l border-border-subtle pl-4 text-xs leading-relaxed text-text-secondary">
                {report.initial_observations.slice(0, 2).map((obs, i) => (
                  <li key={i}>{highlightTimestamps(obs)}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="mt-5 flex flex-wrap gap-2 border-t border-border-subtle pt-4">
            <button
              type="button"
              aria-expanded={isSelected({ type: "observations" })}
              onClick={() => toggleDetail({ type: "observations" })}
              className={triggerClass(isSelected({ type: "observations" }))}
            >
              All Observations ({report.initial_observations.length})
            </button>
            <button
              type="button"
              aria-expanded={isSelected({ type: "limitations" })}
              onClick={() => toggleDetail({ type: "limitations" })}
              className={triggerClass(isSelected({ type: "limitations" }))}
            >
              Limitations ({report.limitations.length})
            </button>
          </div>
        </section>

        <ReportActionsPanel
          shortTerm={report.short_term_actions}
          longTerm={report.long_term_actions}
          detail={detail}
          onToggleDetail={toggleDetail}
          triggerClass={triggerClass}
        />
      </div>

      <ReportDetailSection report={report} selection={detail} onClose={() => setDetail(null)} />
    </div>
  );
}
