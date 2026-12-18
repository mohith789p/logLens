import { apiRequest, setStoredToken } from "./apiClient";
import type {
  AuthResponse,
  LoginRequest,
  RegisterRequest,
  User,
} from "../types/auth";

export async function login(data: LoginRequest): Promise<AuthResponse> {
  const res = await apiRequest<AuthResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(data),
  });
  setStoredToken(res.access_token);
  return res;
}

export async function register(data: RegisterRequest): Promise<AuthResponse> {
  const res = await apiRequest<AuthResponse>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
  setStoredToken(res.access_token);
  return res;
}

export async function getCurrentUser(): Promise<User> {
  return apiRequest<User>("/api/auth/me");
}

export function logout(): void {
  setStoredToken(null);
}
