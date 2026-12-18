import { Link } from "react-router-dom";
import type { Investigation } from "../types/investigation";
import { EyeIcon, FileIcon, SortIcon } from "./Icons";
import { StatusBadge } from "./StatusBadge";

export type SortKey = "title" | "status" | "severity" | "files" | "created_at";

const COLUMNS: { key: SortKey; label: string; hideClass?: string }[] = [
  { key: "title", label: "Title" },
  { key: "status", label: "Status" },
  { key: "severity", label: "Severity" },
  { key: "files", label: "Files", hideClass: "hidden sm:table-cell" },
  { key: "created_at", label: "Created", hideClass: "hidden md:table-cell" },
];

interface HistoryTableProps {
  items: Investigation[];
  totalCount: number;
  page: number;
  totalPages: number;
  pageSize: number;
  sortKey: SortKey;
  sortAsc: boolean;
  onToggleSort: (key: SortKey) => void;
  onPageChange: (page: number) => void;
}

export function HistoryTable({
  items,
  totalCount,
  page,
  totalPages,
  pageSize,
  sortKey,
  sortAsc,
  onToggleSort,
  onPageChange,
}: HistoryTableProps) {
  return (
    <div className="rounded-lg border border-border-subtle bg-midnight-surface">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border-subtle bg-midnight/60 text-xs uppercase tracking-wider text-text-secondary">
            <tr>
              {COLUMNS.map(({ key, label, hideClass }) => {
                const active = sortKey === key;
                return (
                  <th
                    key={key}
                    aria-sort={active ? (sortAsc ? "ascending" : "descending") : "none"}
                    className={`px-4 py-3 font-medium ${hideClass ?? ""}`}
                  >
                    <button
                      type="button"
                      onClick={() => onToggleSort(key)}
                      className={`inline-flex items-center gap-1.5 rounded transition-colors hover:text-cyan-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary ${active ? "text-cyan-primary" : ""}`}
                    >
                      <span>{label}</span>
                      <SortIcon />
                      {active && <span className="sr-only">{sortAsc ? "(ascending)" : "(descending)"}</span>}
                    </button>
                  </th>
                );
              })}
              <th className="px-4 py-3 text-right font-medium">View</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border-subtle">
            {items.map((inv) => (
              <tr key={inv.id} className="transition-colors hover:bg-surface-hover/50">
                <td className="px-4 py-3 font-medium">
                  <Link
                    to={`/investigations/${inv.id}`}
                    className="inline-flex items-center gap-2 text-text-primary transition-colors hover:text-cyan-primary focus-visible:rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
                  >
                    <FileIcon className="h-4 w-4 shrink-0 text-text-secondary" />
                    <span>{inv.title}</span>
                  </Link>
                  {inv.incident_category && (
                    <div className="mt-0.5 pl-6 font-mono text-xs text-text-secondary">{inv.incident_category}</div>
                  )}
                </td>
                <td className="px-4 py-3"><StatusBadge value={inv.status} /></td>
                <td className="px-4 py-3 text-text-secondary">{inv.severity ? <StatusBadge value={inv.severity} /> : "—"}</td>
                <td className="hidden px-4 py-3 tabular-nums text-text-secondary sm:table-cell">
                  {inv.files?.length ?? 0} {inv.files?.length === 1 ? "file" : "files"}
                </td>
                <td className="hidden px-4 py-3 tabular-nums text-text-secondary md:table-cell">
                  {new Date(inv.created_at).toLocaleString()}
                </td>
                <td className="px-4 py-3 text-right">
                  <Link
                    to={`/investigations/${inv.id}`}
                    aria-label={`View ${inv.title}`}
                    className="inline-flex rounded p-1.5 text-text-secondary transition-colors hover:bg-elevated hover:text-cyan-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
                  >
                    <EyeIcon />
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle bg-midnight/40 px-4 py-2.5 text-xs tabular-nums text-text-secondary">
        <span>
          Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, totalCount)} of {totalCount}
        </span>
        {totalPages > 1 && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              aria-label="Previous page"
              className="rounded border border-border-subtle bg-midnight px-2.5 py-1 text-text-primary transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary disabled:cursor-not-allowed disabled:opacity-40"
            >
              Prev
            </button>
            <span>Page {page} of {totalPages}</span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              aria-label="Next page"
              className="rounded border border-border-subtle bg-midnight px-2.5 py-1 text-text-primary transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary disabled:cursor-not-allowed disabled:opacity-40"
            >
              Next
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
