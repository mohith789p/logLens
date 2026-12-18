const STATUS_STYLES: Record<string, string> = {
  high: "border-red-500/40 bg-red-500/15 text-red-300",
  critical: "border-red-500/40 bg-red-500/15 text-red-300",
  failed: "border-red-500/40 bg-red-500/15 text-red-300",
  medium: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  probable: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  low: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  completed: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  confirmed: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  inconclusive: "border-slate-500/40 bg-slate-500/15 text-text-secondary",
  created: "border-slate-500/40 bg-slate-500/15 text-text-secondary",
  uploaded: "border-slate-500/40 bg-slate-500/15 text-text-secondary",
  preprocessing: "border-cyan-primary/40 bg-cyan-primary/15 text-cyan-primary",
  analysis: "border-cyan-primary/40 bg-cyan-primary/15 text-cyan-primary",
  investigating: "border-cyan-primary/40 bg-cyan-primary/15 text-cyan-primary",
  validating: "border-cyan-primary/40 bg-cyan-primary/15 text-cyan-primary",
  recommending: "border-cyan-primary/40 bg-cyan-primary/15 text-cyan-primary",
};

const DEFAULT_STYLE = "border-cyan-primary/40 bg-cyan-primary/15 text-cyan-primary";

export function StatusBadge({ value }: { value: string }) {
  const style = STATUS_STYLES[value.toLowerCase()] ?? DEFAULT_STYLE;
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium uppercase tracking-wider ${style}`}
    >
      {value}
    </span>
  );
}
