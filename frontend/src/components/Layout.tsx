import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ROUTES } from "../routes";
import { ChevronDownIcon, SearchIcon } from "./Icons";

export function Layout() {
  const { user, logout } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [draftSearch, setDraftSearch] = useState(searchParams.get("q") ?? "");
  const menuRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  const isHistoryPage = location.pathname === ROUTES.HOME;

  useEffect(() => {
    setDraftSearch(searchParams.get("q") ?? "");
  }, [searchParams, location.pathname]);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && menuOpen) {
        setMenuOpen(false);
        triggerRef.current?.focus();
      }
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [menuOpen]);

  function handleSearchChange(value: string) {
    setDraftSearch(value);
    if (!isHistoryPage) return;
    const next = new URLSearchParams(searchParams);
    if (value) next.set("q", value);
    else next.delete("q");
    setSearchParams(next, { replace: true });
  }

  function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = draftSearch.trim();
    navigate(trimmed ? `${ROUTES.HOME}?q=${encodeURIComponent(trimmed)}` : ROUTES.HOME);
  }

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `whitespace-nowrap rounded-md px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary ${
      isActive
        ? "bg-cyan-primary/15 text-cyan-primary"
        : "text-text-secondary hover:bg-surface-hover hover:text-text-primary"
    }`;

  return (
    <div className="min-h-screen bg-midnight text-text-primary">
      <header className="border-b border-border-subtle bg-midnight-surface">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-4 sm:gap-6">
            <Link
              to={ROUTES.HOME}
              className="text-base font-bold tracking-tight text-cyan-primary focus-visible:rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
            >
              LogLens
            </Link>
            <nav aria-label="Primary" className="flex items-center gap-1 sm:gap-2">
              <NavLink to={ROUTES.HOME} end className={linkClass}>
                History
              </NavLink>
              <NavLink to={ROUTES.NEW_INVESTIGATION} className={linkClass}>
                New Investigation
              </NavLink>
            </nav>
          </div>

          <form
            onSubmit={handleSearchSubmit}
            role="search"
            className="order-last relative w-full sm:order-none sm:w-64 md:w-72"
          >
            <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-secondary" />
            <input
              type="search"
              value={draftSearch}
              onChange={(e) => handleSearchChange(e.target.value)}
              placeholder={isHistoryPage ? "Filter investigations..." : "Search investigations (Enter)..."}
              aria-label="Search investigations"
              className="w-full rounded-md border border-border-subtle bg-midnight py-1.5 pl-9 pr-3 text-sm text-text-primary placeholder:text-text-secondary transition-colors focus-visible:border-cyan-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary/40"
            />
          </form>

          <div className="relative flex items-center" ref={menuRef}>
            <button
              ref={triggerRef}
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-expanded={menuOpen}
              aria-haspopup="menu"
              aria-label="Account menu"
              className="inline-flex max-w-[180px] items-center gap-1.5 rounded-md border border-border-subtle bg-midnight px-2.5 py-1.5 text-xs font-medium text-text-primary transition-colors hover:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary sm:max-w-[220px]"
            >
              <span className="truncate">{user?.email ?? "Account"}</span>
              <ChevronDownIcon className="h-3.5 w-3.5 shrink-0 text-text-secondary" />
            </button>

            {menuOpen && (
              <div
                role="menu"
                className="absolute right-0 top-full z-20 mt-1.5 w-56 rounded-md border border-border-subtle bg-elevated p-1.5 shadow-lg"
              >
                <div className="truncate border-b border-border-subtle px-2.5 py-2 text-xs text-text-secondary">
                  {user?.email}
                </div>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    logout();
                  }}
                  className="mt-1 w-full rounded px-2.5 py-1.5 text-left text-sm font-medium text-red-300 transition-colors hover:bg-red-500/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-primary"
                >
                  Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  );
}
