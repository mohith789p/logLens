import type { Investigation, InvestigationStatus } from "../types/investigation";
import { CheckIcon } from "./Icons";

interface StageDef {
  label: string;
  description: string;
}

const STAGES: StageDef[] = [
  { label: "Ingest & Parse Logs", description: "Normalizing timestamps, parsing entries, and grouping patterns." },
  { label: "Analysis Agent", description: "Detecting anomalies, error spikes, and affected services." },
  { label: "Investigation Agent", description: "Correlating root-cause hypotheses and validating evidence." },
  { label: "Resolution Agent", description: "Synthesizing short-term and long-term remediation actions." },
];

const STATUS_TO_STAGE_INDEX: Partial<Record<InvestigationStatus, number>> = {
  preprocessing: 0,
  analysis: 1,
  investigating: 2,
  validating: 2,
  recommending: 3,
};

export function formatElapsed(createdAt: string, nowMs: number): string {
  const diffSec = Math.max(0, Math.floor((nowMs - new Date(createdAt).getTime()) / 1000));
  const mins = String(Math.floor(diffSec / 60)).padStart(2, "0");
  const secs = String(diffSec % 60).padStart(2, "0");
  return `${mins}:${secs}s`;
}

export function InvestigationProgressView({ investigation }: { investigation: Investigation }) {
  const activeIdx = STATUS_TO_STAGE_INDEX[investigation.status] ?? 0;
  const activeStage = STAGES[activeIdx];
  const files = investigation.files ?? [];

  return (
    <div className="space-y-5">
      <section aria-label="Investigation pipeline progress" className="rounded-lg border border-border-subtle bg-midnight-surface p-5">
        <ol className="grid gap-4 md:grid-cols-4">
          {STAGES.map((stage, idx) => {
            const state = idx < activeIdx ? "done" : idx === activeIdx ? "active" : "pending";
            return (
              <li
                key={stage.label}
                aria-current={state === "active" ? "step" : undefined}
                className={`flex items-start gap-3 rounded-md border p-3 ${
                  state === "active"
                    ? "border-cyan-primary/50 bg-midnight"
                    : state === "done"
                      ? "border-emerald-500/30 bg-midnight/60"
                      : "border-border-subtle bg-midnight/40"
                }`}
              >
                <div
                  className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-xs font-semibold ${
                    state === "done"
                      ? "border-emerald-500/60 bg-emerald-500/15 text-emerald-300"
                      : state === "active"
                        ? "border-cyan-primary bg-cyan-primary/15 text-cyan-primary"
                        : "border-border-subtle bg-midnight text-text-secondary"
                  }`}
                >
                  {state === "done" ? (
                    <CheckIcon className="h-3.5 w-3.5" />
                  ) : state === "active" ? (
                    <span
                      aria-hidden="true"
                      className="h-3 w-3 animate-spin rounded-full border-2 border-cyan-primary border-t-transparent motion-reduce:animate-none"
                    />
                  ) : (
                    idx + 1
                  )}
                </div>
                <div className="min-w-0">
                  <p className={`text-xs font-semibold ${state === "pending" ? "text-text-secondary" : "text-text-primary"}`}>
                    {stage.label}
                  </p>
                  <p className="mt-0.5 text-[11px] capitalize text-text-secondary">{state}</p>
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="rounded-lg border border-border-subtle bg-midnight-surface p-5">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-cyan-primary">
            Current Stage
          </h2>
          <p className="mt-2 text-sm font-medium text-text-primary">{activeStage.label}</p>
          <p className="mt-1 text-sm text-text-secondary">{activeStage.description}</p>
          <p className="mt-3 text-xs text-text-secondary">
            Backend status: <span className="font-mono text-text-primary">{investigation.status}</span>
          </p>
        </section>

        <section className="rounded-lg border border-border-subtle bg-midnight-surface p-5">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-cyan-primary">
            Input Log Files ({files.length})
          </h2>
          {files.length === 0 ? (
            <p className="mt-2 text-sm text-text-secondary">No file metadata available.</p>
          ) : (
            <ul className="mt-2 divide-y divide-border-subtle text-sm">
              {files.map((f) => (
                <li key={f.id} className="flex items-center justify-between gap-3 py-1.5">
                  <span className="truncate font-mono text-xs text-text-primary">{f.filename}</span>
                  <span className="shrink-0 text-xs tabular-nums text-text-secondary">
                    {(f.size_bytes / 1024).toFixed(1)} KB
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div
        role="status"
        aria-live="polite"
        className="rounded-lg border border-border-subtle bg-midnight-surface px-4 py-3 text-sm text-text-secondary"
      >
        Investigation is running (<span className="font-mono text-text-primary">{investigation.status}</span>). This page polls automatically every 3 seconds.
      </div>
    </div>
  );
}
