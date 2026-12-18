import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeftIcon } from "../components/Icons";
import { formatElapsed, InvestigationProgressView } from "../components/InvestigationProgressView";
import { ReportView } from "../components/ReportView";
import { StatusBadge } from "../components/StatusBadge";
import { ROUTES } from "../routes";
import { getInvestigation, startAnalysis } from "../services/investigationService";
import { getReport } from "../services/reportService";
import type { Investigation } from "../types/investigation";
import type { InvestigationReport } from "../types/report";

const TERMINAL_STATES = new Set(["created", "uploaded", "completed", "failed"]);

export function InvestigationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [investigation, setInvestigation] = useState<Investigation | null>(null);
  const [report, setReport] = useState<InvestigationReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const statusRef = useRef<string | undefined>(undefined);

  const isRunning = Boolean(investigation && !TERMINAL_STATES.has(investigation.status));

  useEffect(() => {
    statusRef.current = investigation?.status;
  }, [investigation?.status]);

  useEffect(() => {
    if (!isRunning) return;
    const t = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(t);
  }, [isRunning]);

  useEffect(() => {
    if (!id) return;
    let active = true;

    async function load() {
      try {
        const inv = await getInvestigation(id!);
        if (!active) return;
        setInvestigation(inv);
        if (inv.status === "completed") {
          const rep = await getReport(id!);
          if (active) setReport(rep);
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load investigation");
      }
    }

    load();
    const timer = setInterval(() => {
      if (statusRef.current && TERMINAL_STATES.has(statusRef.current)) return;
      load();
    }, 3000);

    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [id]);

  async function handleStart() {
    if (!id || starting) return;
    setError(null);
    setStarting(true);
    try {
      setInvestigation(await startAnalysis(id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start analysis");
    } finally {
      setStarting(false);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <Link
          to={ROUTES.HOME}
          className="inline-flex items-center gap-1.5 rounded text-sm font-medium text-text-secondary transition-colors hover:text-cyan-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
        >
          <ArrowLeftIcon className="h-4 w-4" />
          <span>Back to History</span>
        </Link>
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {!investigation && !error && (
        <div role="status" aria-live="polite" className="rounded-lg border border-border-subtle bg-midnight-surface p-8 text-center text-sm text-text-secondary">
          Loading investigation...
        </div>
      )}

      {investigation && (
        <>
          <header className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border-subtle bg-midnight-surface px-5 py-4">
            <div className="min-w-0 space-y-1.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <h1 className="text-xl font-semibold tracking-tight text-text-primary">{investigation.title}</h1>
                {investigation.severity && <StatusBadge value={investigation.severity} />}
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs text-text-secondary">
                <span className="tabular-nums">Created {new Date(investigation.created_at).toLocaleString()}</span>
                {report?.affected_services.map((svc) => (
                  <span key={svc} className="rounded border border-border-subtle bg-midnight px-2 py-0.5 font-mono text-[11px] text-cyan-primary">
                    {svc}
                  </span>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {isRunning && (
                <span className="rounded-md border border-border-subtle bg-midnight px-3 py-1 font-mono text-xs tabular-nums text-text-primary">
                  Elapsed: {formatElapsed(investigation.created_at, nowMs)}
                </span>
              )}
              <div className="inline-flex items-center gap-2">
                {isRunning && (
                  <span aria-hidden="true" className="h-2 w-2 animate-pulse rounded-full bg-cyan-primary motion-reduce:animate-none" />
                )}
                <StatusBadge value={investigation.status} />
              </div>
              {investigation.status === "uploaded" && (
                <button
                  type="button"
                  disabled={starting}
                  onClick={handleStart}
                  className="rounded-md bg-cyan-primary px-4 py-1.5 text-sm font-semibold text-midnight transition-colors hover:bg-cyan-bright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary focus-visible:ring-offset-2 focus-visible:ring-offset-midnight-surface disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {starting ? "Starting..." : "Analyze"}
                </button>
              )}
            </div>
          </header>

          {investigation.status === "created" && (
            <div className="rounded-lg border border-border-subtle bg-midnight-surface p-5 text-sm text-text-secondary">
              This investigation has been created, but no log files have been uploaded yet.
            </div>
          )}

          {investigation.status === "failed" && (
            <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
              {investigation.error_message ?? "Investigation failed."}
            </div>
          )}

          {isRunning && <InvestigationProgressView investigation={investigation} />}

          {report && <ReportView report={report} />}
        </>
      )}
    </div>
  );
}
