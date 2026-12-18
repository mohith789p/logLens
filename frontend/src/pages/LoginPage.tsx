import { useNavigate } from "react-router-dom";
import { AuthForm } from "../components/AuthForm";
import { useAuth } from "../context/AuthContext";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();

  async function handleLogin(email: string, password: string) {
    await login({ email, password });
    navigate("/investigations");
  }

  return (
    <AuthForm
      title="Sign in to your account"
      submitLabel="Sign In"
      footerText="Don't have an account?"
      footerLinkText="Register"
      footerTo="/register"
      passwordAutoComplete="current-password"
      onSubmit={handleLogin}
    />
  );
}
