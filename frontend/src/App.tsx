import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { ErrorPage } from "./pages/ErrorPage";
import { HistoryPage } from "./pages/HistoryPage";
import { InvestigationDetailPage } from "./pages/InvestigationDetailPage";
import { LoginPage } from "./pages/LoginPage";
import { NewInvestigationPage } from "./pages/NewInvestigationPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ROUTES } from "./routes";

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <ErrorBoundary>
          <Routes>
            <Route path="/" element={<Navigate to={ROUTES.HOME} replace />} />
            <Route path={ROUTES.LOGIN} element={<LoginPage />} />
            <Route path={ROUTES.REGISTER} element={<RegisterPage />} />
            <Route element={<ProtectedRoute />}>
              <Route element={<Layout />}>
                <Route path={ROUTES.HOME} element={<HistoryPage />} />
                <Route
                  path={ROUTES.NEW_INVESTIGATION}
                  element={<NewInvestigationPage />}
                />
                <Route
                  path={ROUTES.INVESTIGATION_DETAIL}
                  element={<InvestigationDetailPage />}
                />
              </Route>
            </Route>
            <Route path="*" element={<ErrorPage statusCode={404} />} />
          </Routes>
        </ErrorBoundary>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
