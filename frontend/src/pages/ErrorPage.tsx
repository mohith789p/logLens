import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ROUTES } from "../routes";

export interface ErrorPageProps {
  statusCode?: 404 | 500;
  onReset?: () => void;
}

const COPY: Record<404 | 500, { badge: string; title: string; description: string }> = {
  404: {
    badge: "404 · Page Not Found",
    title: "We couldn't find that page",
    description:
      "The link may be broken or the page may have moved. Return to a safe starting point below.",
  },
  500: {
    badge: "500 · Application Error",
    title: "Something went wrong",
    description:
      "An unexpected error occurred while rendering this view. No action was lost—you can safely return below.",
  },
};

export function ErrorPage({ statusCode = 404, onReset }: ErrorPageProps) {
  const { user, loading } = useAuth();
  const navigate = useNavigate();
  const copy = COPY[statusCode];

  const destination = user ? ROUTES.HOME : ROUTES.LOGIN;
  const primaryLabel = user ? "Go to Home" : "Go to Login";

  function handlePrimary() {
    if (loading) return;
    onReset?.();
    navigate(destination, { replace: true });
  }

  function handleGoBack() {
    if (loading) return;
    onReset?.();
    const historyIdx = (window.history.state as { idx?: number } | null)?.idx;
    if (typeof historyIdx === "number" ? historyIdx > 0 : window.history.length > 1) {
      navigate(-1);
    } else {
      navigate(destination, { replace: true });
    }
  }

  return (
    <main
      aria-labelledby="error-page-heading"
      className="flex min-h-screen items-center justify-center bg-midnight px-4 py-12 text-text-primary"
    >
      <section className="w-full max-w-lg rounded-lg border border-border-subtle bg-midnight-surface p-6 sm:p-8">
        <div className="mb-4 inline-flex items-center rounded-md border border-cyan-primary/35 bg-cyan-primary/10 px-2.5 py-1 text-xs font-semibold uppercase tracking-wider text-cyan-primary">
          {copy.badge}
        </div>

        <h1
          id="error-page-heading"
          className="text-2xl font-semibold tracking-tight text-text-primary sm:text-3xl"
        >
          {copy.title}
        </h1>

        <p className="mt-3 text-sm leading-relaxed text-text-secondary sm:text-base">
          {copy.description}
        </p>

        <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center">
          {loading ? (
            <div
              role="status"
              aria-live="polite"
              className="inline-flex items-center justify-center rounded-md border border-border-subtle bg-midnight px-4 py-2.5 text-sm text-text-secondary"
            >
              Checking session...
            </div>
          ) : (
            <>
              <button
                type="button"
                onClick={handlePrimary}
                className="inline-flex items-center justify-center rounded-md bg-cyan-primary px-4 py-2.5 text-sm font-semibold text-midnight transition-colors hover:bg-cyan-bright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary focus-visible:ring-offset-2 focus-visible:ring-offset-midnight-surface"
              >
                {primaryLabel}
              </button>
              <button
                type="button"
                onClick={handleGoBack}
                className="inline-flex items-center justify-center rounded-md border border-border-subtle bg-midnight px-4 py-2.5 text-sm font-medium text-text-primary transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
              >
                Go Back
              </button>
            </>
          )}
        </div>
      </section>
    </main>
  );
}
