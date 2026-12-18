import { useId, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

interface AuthFormProps {
  title: string;
  submitLabel: string;
  footerText: string;
  footerLinkText: string;
  footerTo: string;
  passwordAutoComplete: "current-password" | "new-password";
  passwordMinLength?: number;
  passwordHint?: string;
  onSubmit: (email: string, password: string) => Promise<void>;
}

export function AuthForm({
  title,
  submitLabel,
  footerText,
  footerLinkText,
  footerTo,
  passwordAutoComplete,
  passwordMinLength,
  passwordHint,
  onSubmit,
}: AuthFormProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const emailId = useId();
  const passwordId = useId();
  const hintId = useId();

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onSubmit(email.trim(), password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-midnight px-4 py-12">
      <div className="w-full max-w-md rounded-lg border border-border-subtle bg-midnight-surface p-6 sm:p-8">
        <div className="mb-6">
          <p className="text-sm font-semibold tracking-tight text-cyan-primary">LogLens</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tight text-text-primary">{title}</h1>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-5 rounded-md border border-red-500/40 bg-red-500/10 px-3.5 py-2.5 text-sm text-red-300"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor={emailId} className="mb-1.5 block text-sm font-medium text-text-primary">
              Email address
            </label>
            <input
              id={emailId}
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@company.com"
              className="w-full rounded-md border border-border-subtle bg-midnight px-3 py-2 text-sm text-text-primary placeholder:text-text-secondary/60 transition-colors focus-visible:border-cyan-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary/40"
            />
          </div>

          <div>
            <label htmlFor={passwordId} className="mb-1.5 block text-sm font-medium text-text-primary">
              Password
            </label>
            <input
              id={passwordId}
              type="password"
              required
              minLength={passwordMinLength}
              autoComplete={passwordAutoComplete}
              aria-describedby={passwordHint ? hintId : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-md border border-border-subtle bg-midnight px-3 py-2 text-sm text-text-primary placeholder:text-text-secondary/60 transition-colors focus-visible:border-cyan-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary/40"
            />
            {passwordHint && (
              <p id={hintId} className="mt-1.5 text-xs text-text-secondary">
                {passwordHint}
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md bg-cyan-primary px-4 py-2.5 text-sm font-semibold text-midnight transition-colors hover:bg-cyan-bright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary focus-visible:ring-offset-2 focus-visible:ring-offset-midnight-surface disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? "Please wait..." : submitLabel}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-text-secondary">
          {footerText}{" "}
          <Link
            to={footerTo}
            className="font-medium text-cyan-primary hover:text-cyan-bright hover:underline focus-visible:rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
          >
            {footerLinkText}
          </Link>
        </p>
      </div>
    </main>
  );
}
