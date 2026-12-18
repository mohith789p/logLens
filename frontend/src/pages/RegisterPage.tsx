import { useNavigate } from "react-router-dom";
import { AuthForm } from "../components/AuthForm";
import { useAuth } from "../context/AuthContext";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  async function handleRegister(email: string, password: string) {
    await register({ email, password });
    navigate("/investigations");
  }

  return (
    <AuthForm
      title="Create a new account"
      submitLabel="Create Account"
      footerText="Already have an account?"
      footerLinkText="Sign In"
      footerTo="/login"
      passwordAutoComplete="new-password"
      passwordMinLength={6}
      passwordHint="Must be at least 6 characters."
      onSubmit={handleRegister}
    />
  );
}
