import { useId, useRef, useState, type ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import { StagedFileList, UploadedFileList } from "../components/StagedFileList";
import { createInvestigation, startAnalysis, uploadFiles } from "../services/investigationService";
import type { UploadedFileMeta } from "../types/investigation";

export function NewInvestigationPage() {
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFileMeta[]>([]);
  const [investigationId, setInvestigationId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<"upload" | "analyze" | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const titleId = useId();
  const fileId = useId();
  const titleHintId = useId();

  function clearFileInput() {
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    const invalid = files.filter((f) => {
      const lower = f.name.toLowerCase();
      return !lower.endsWith(".txt") && !lower.endsWith(".log");
    });
    if (invalid.length > 0) {
      setError("Only .txt and .log files are supported.");
      clearFileInput();
      return;
    }
    setError(null);
    setSelectedFiles(files);
  }

  async function handleUpload() {
    if (!title.trim()) return setError("Please enter an investigation title.");
    if (selectedFiles.length === 0) return setError("Please select at least one .txt or .log file.");
    setError(null);
    setBusyAction("upload");
    try {
      const invId = investigationId ?? (await createInvestigation({ title: title.trim() })).id;
      setInvestigationId(invId);
      const uploaded = await uploadFiles(invId, selectedFiles);
      setUploadedFiles((prev) => [...prev, ...uploaded]);
      setSelectedFiles([]);
      clearFileInput();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleAnalyze() {
    if (!investigationId || busyAction) return;
    setError(null);
    setBusyAction("analyze");
    try {
      await startAnalysis(investigationId);
      navigate(`/investigations/${investigationId}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start analysis");
    } finally {
      setBusyAction(null);
    }
  }

  const busy = busyAction !== null;

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-text-primary">New Investigation</h1>
        <p className="mt-1 text-sm text-text-secondary">
          Step 1: Name your investigation and upload log files. Step 2: Start automated analysis.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      <section className="space-y-4 rounded-lg border border-border-subtle bg-midnight-surface p-5 sm:p-6">
        <div className="flex items-center justify-between border-b border-border-subtle pb-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-cyan-primary">1. Details &amp; Log Upload</h2>
          {investigationId && <span className="text-xs font-medium text-emerald-300">Investigation created</span>}
        </div>

        <div>
          <label htmlFor={titleId} className="mb-1.5 block text-sm font-medium text-text-primary">Investigation Title</label>
          <input
            id={titleId}
            type="text"
            placeholder="e.g., Payment Service 504 Timeouts"
            value={title}
            disabled={Boolean(investigationId) || busy}
            aria-describedby={investigationId ? titleHintId : undefined}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full rounded-md border border-border-subtle bg-midnight px-3 py-2 text-sm text-text-primary placeholder:text-text-secondary/60 transition-colors focus-visible:border-cyan-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary/40 disabled:cursor-not-allowed disabled:opacity-60"
          />
          {investigationId && (
            <p id={titleHintId} className="mt-1.5 text-xs text-text-secondary">
              Title is locked after the investigation is created. You can still upload additional log files below.
            </p>
          )}
        </div>

        <div>
          <label htmlFor={fileId} className="mb-1.5 block text-sm font-medium text-text-primary">Log Files (.txt, .log)</label>
          <input
            ref={fileInputRef}
            id={fileId}
            type="file"
            accept=".txt,.log"
            multiple
            disabled={busy}
            onChange={handleFileChange}
            className="block w-full text-sm text-text-secondary file:mr-4 file:rounded-md file:border file:border-border-subtle file:bg-midnight file:px-3 file:py-2 file:text-sm file:font-medium file:text-cyan-primary file:transition-colors hover:file:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
          />
        </div>

        <StagedFileList
          files={selectedFiles}
          disabled={busy}
          onRemove={(idx) => { setSelectedFiles((prev) => prev.filter((_, i) => i !== idx)); clearFileInput(); }}
        />

        <button
          type="button"
          onClick={handleUpload}
          disabled={busy || selectedFiles.length === 0 || !title.trim()}
          className="rounded-md border border-cyan-primary/50 bg-cyan-primary/10 px-4 py-2 text-sm font-medium text-cyan-primary transition-colors hover:bg-cyan-primary/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busyAction === "upload" ? "Uploading..." : uploadedFiles.length > 0 ? "Upload Additional Files" : "Upload Files"}
        </button>
      </section>

      <section className="space-y-4 rounded-lg border border-border-subtle bg-midnight-surface p-5 sm:p-6">
        <h2 className="border-b border-border-subtle pb-3 text-xs font-semibold uppercase tracking-wider text-cyan-primary">
          2. Run Analysis {uploadedFiles.length > 0 ? `(${uploadedFiles.length} uploaded)` : ""}
        </h2>
        <UploadedFileList files={uploadedFiles} />
        <button
          type="button"
          onClick={handleAnalyze}
          disabled={busy || uploadedFiles.length === 0}
          className="w-full rounded-md bg-cyan-primary px-4 py-2.5 text-sm font-semibold text-midnight transition-colors hover:bg-cyan-bright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary focus-visible:ring-offset-2 focus-visible:ring-offset-midnight-surface disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busyAction === "analyze" ? "Starting Analysis..." : "Start Analysis"}
        </button>
      </section>
    </div>
  );
}
