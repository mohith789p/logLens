import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export function ProtectedRoute() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="flex min-h-screen items-center justify-center bg-midnight text-sm text-text-secondary"
      >
        Loading session...
      </div>
    );
  }

  return user ? <Outlet /> : <Navigate to="/login" replace />;
}
