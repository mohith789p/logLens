import type { UploadedFileMeta } from "../types/investigation";
import { CloseIcon } from "./Icons";

interface StagedListProps {
  files: File[];
  disabled?: boolean;
  onRemove: (index: number) => void;
}

export function StagedFileList({ files, disabled, onRemove }: StagedListProps) {
  if (files.length === 0) return null;

  return (
    <div className="rounded-md border border-border-subtle bg-midnight p-3">
      <p className="mb-2 text-xs font-medium uppercase tracking-wider text-text-secondary">
        Staged for upload ({files.length})
      </p>
      <ul className="divide-y divide-border-subtle text-sm">
        {files.map((file, idx) => (
          <li key={`${file.name}-${idx}`} className="flex items-center justify-between gap-3 py-1.5">
            <span className="truncate text-text-primary">{file.name}</span>
            <div className="flex shrink-0 items-center gap-3">
              <span className="text-xs tabular-nums text-text-secondary">
                {(file.size / 1024).toFixed(1)} KB
              </span>
              <button
                type="button"
                disabled={disabled}
                onClick={() => onRemove(idx)}
                aria-label={`Remove ${file.name}`}
                className="rounded p-1 text-text-secondary transition-colors hover:bg-surface-hover hover:text-red-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
              >
                <CloseIcon />
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function UploadedFileList({ files }: { files: UploadedFileMeta[] }) {
  if (files.length === 0) {
    return (
      <p className="text-sm text-text-secondary">
        Upload at least one log file above to enable analysis.
      </p>
    );
  }

  return (
    <ul className="divide-y divide-border-subtle text-sm">
      {files.map((f) => (
        <li key={f.id} className="flex items-center justify-between gap-3 py-2">
          <span className="truncate text-text-primary">{f.filename}</span>
          <span className="shrink-0 tabular-nums text-text-secondary">
            {(f.size_bytes / 1024).toFixed(1)} KB
          </span>
        </li>
      ))}
    </ul>
  );
}
