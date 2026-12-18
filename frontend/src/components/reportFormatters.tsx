import type { ReactNode } from "react";
import type { InvestigationReport } from "../types/report";

const TIME_RE = /(\b\d{2}:\d{2}(?::\d{2})?\b)/g;

export function highlightTimestamps(text: string): ReactNode[] {
  return text.split(TIME_RE).map((part, idx) =>
    TIME_RE.test(part) ? (
      <strong key={idx} className="font-semibold tabular-nums text-cyan-primary">
        {part}
      </strong>
    ) : (
      <span key={idx}>{part}</span>
    )
  );
}

export function extractPeakSaturation(report: InvestigationReport): string {
  let maxActive = 0;
  let poolMax = 0;
  let maxWaiting = 0;

  for (const f of report.root_cause_findings) {
    for (const ev of f.supporting_evidence) {
      const mActive = ev.raw.match(/active=(\d+)\s+max=(\d+)/i);
      if (mActive) {
        maxActive = Math.max(maxActive, Number(mActive[1]));
        poolMax = Math.max(poolMax, Number(mActive[2]));
      }
      const mWait = ev.raw.match(/waiting_requests=(\d+)/i);
      if (mWait) {
        maxWaiting = Math.max(maxWaiting, Number(mWait[1]));
      }
    }
  }

  if (poolMax > 0) {
    return maxWaiting > 0
      ? `${maxActive}/${poolMax} Connections | ${maxWaiting} Waiting`
      : `${maxActive}/${poolMax} Connections`;
  }
  return "—";
}

export function detectLogLevel(raw: string): "ERROR" | "WARNING" | "INFO" | null {
  if (/\b(ERROR|CRITICAL|FATAL)\b/i.test(raw)) return "ERROR";
  if (/\b(WARNING|WARN)\b/i.test(raw)) return "WARNING";
  if (/\bINFO\b/i.test(raw)) return "INFO";
  return null;
}
