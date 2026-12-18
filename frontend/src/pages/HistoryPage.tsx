import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { HistoryTable, type SortKey } from "../components/HistoryTable";
import { ROUTES } from "../routes";
import { listInvestigations } from "../services/investigationService";
import type { Investigation } from "../types/investigation";

const PAGE_SIZE = 10;

export function HistoryPage() {
  const [items, setItems] = useState<Investigation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sortKey, setSortKey] = useState<SortKey>("created_at");
  const [sortAsc, setSortAsc] = useState(false);
  const [page, setPage] = useState(1);
  const [searchParams] = useSearchParams();
  const query = (searchParams.get("q") ?? "").trim().toLowerCase();

  useEffect(() => {
    listInvestigations()
      .then(setItems)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load history"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => setPage(1), [query]);

  const filtered = useMemo(() => {
    const base = query
      ? items.filter((inv) =>
          [inv.title, inv.status, inv.severity ?? "", inv.incident_category ?? ""]
            .some((v) => v.toLowerCase().includes(query))
        )
      : items;

    return [...base].sort((a, b) => {
      const av = sortKey === "files" ? (a.files?.length ?? 0) : String(a[sortKey] ?? "");
      const bv = sortKey === "files" ? (b.files?.length ?? 0) : String(b[sortKey] ?? "");
      const cmp = typeof av === "number" && typeof bv === "number" ? av - bv : String(av).localeCompare(String(bv));
      return sortAsc ? cmp : -cmp;
    });
  }, [items, query, sortKey, sortAsc]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const visible = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  function toggleSort(key: SortKey) {
    if (sortKey === key) setSortAsc((p) => !p);
    else {
      setSortKey(key);
      setSortAsc(true);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-semibold tracking-tight text-text-primary">Investigation History</h1>
          <span className="rounded-md border border-border-subtle bg-midnight-surface px-2.5 py-0.5 text-xs font-medium tabular-nums text-text-secondary">
            {filtered.length}
          </span>
        </div>
        <Link
          to={ROUTES.NEW_INVESTIGATION}
          className="rounded-md bg-cyan-primary px-4 py-2 text-sm font-semibold text-midnight transition-colors hover:bg-cyan-bright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary focus-visible:ring-offset-2 focus-visible:ring-offset-midnight"
        >
          + New Investigation
        </Link>
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {loading ? (
        <div role="status" aria-live="polite" className="rounded-lg border border-border-subtle bg-midnight-surface p-8 text-center text-sm text-text-secondary">
          Loading investigations...
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-lg border border-border-subtle bg-midnight-surface p-8 text-center text-sm text-text-secondary">
          <p>{query ? `No investigations matching "${query}".` : "No investigations yet. Start by uploading log files."}</p>
          {!query && (
            <Link
              to={ROUTES.NEW_INVESTIGATION}
              className="mt-3 inline-block font-medium text-cyan-primary hover:text-cyan-bright hover:underline focus-visible:rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
            >
              Create your first investigation
            </Link>
          )}
        </div>
      ) : (
        <HistoryTable
          items={visible}
          totalCount={filtered.length}
          page={safePage}
          totalPages={totalPages}
          pageSize={PAGE_SIZE}
          sortKey={sortKey}
          sortAsc={sortAsc}
          onToggleSort={toggleSort}
          onPageChange={setPage}
        />
      )}
    </div>
  );
}
