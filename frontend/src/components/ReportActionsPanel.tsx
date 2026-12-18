import { useState } from "react";
import type { RecommendationAction } from "../types/report";
import { ArrowRightIcon } from "./Icons";
import type { DetailSelection } from "./ReportDetailSection";
import { StatusBadge } from "./StatusBadge";

interface ReportActionsPanelProps {
  shortTerm: RecommendationAction[];
  longTerm: RecommendationAction[];
  detail: DetailSelection;
  onToggleDetail: (selection: Exclude<DetailSelection, null>) => void;
  triggerClass: (active: boolean) => string;
}

export function ReportActionsPanel({
  shortTerm,
  longTerm,
  detail,
  onToggleDetail,
  triggerClass,
}: ReportActionsPanelProps) {
  const [actionTab, setActionTab] = useState<"short" | "long">("short");
  const actions = actionTab === "short" ? shortTerm : longTerm;

  return (
    <section className="rounded-lg border border-border-subtle bg-midnight-surface p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-cyan-primary">Recommended Actions</h2>
        <div role="tablist" aria-label="Action timeframe" className="flex rounded-md border border-border-subtle bg-midnight p-0.5 text-xs">
          <button
            type="button"
            role="tab"
            aria-selected={actionTab === "short"}
            onClick={() => setActionTab("short")}
            className={`rounded px-2.5 py-1 font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary ${
              actionTab === "short" ? "bg-cyan-primary/15 text-cyan-primary" : "text-text-secondary hover:text-text-primary"
            }`}
          >
            Short-Term ({shortTerm.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={actionTab === "long"}
            onClick={() => setActionTab("long")}
            className={`rounded px-2.5 py-1 font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary ${
              actionTab === "long" ? "bg-cyan-primary/15 text-cyan-primary" : "text-text-secondary hover:text-text-primary"
            }`}
          >
            Long-Term ({longTerm.length})
          </button>
        </div>
      </div>

      <ul role="tabpanel" className="divide-y divide-border-subtle">
        {actions.length === 0 ? (
          <li className="py-6 text-center text-sm text-text-secondary">No recommendations in this category.</li>
        ) : (
          actions.map((act, i) => {
            const active = detail?.type === "action" && detail.group === actionTab && detail.index === i;
            return (
              <li key={i} className="flex min-h-12 items-start justify-between gap-3 py-3">
                <div className="flex min-w-0 items-start gap-2.5">
                  {act.priority && <StatusBadge value={act.priority} />}
                  <span className="break-words text-sm font-medium text-text-primary">{act.action}</span>
                </div>
                <button
                  type="button"
                  aria-expanded={active}
                  onClick={() => onToggleDetail({ type: "action", group: actionTab, index: i })}
                  className={`shrink-0 ${triggerClass(active)}`}
                >
                  <span>{active ? "Hide" : "Inspect"}</span>
                  <ArrowRightIcon />
                </button>
              </li>
            );
          })
        )}
      </ul>
    </section>
  );
}
