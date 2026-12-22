import { apiGet, apiPost } from "./api";

export type UserRole = "ADMIN" | "ANALYST" | "OFFICER" | "CONSUMER" | "FIELD_PERSON";

export interface AuthUser {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

export const login = (credentials: LoginCredentials) =>
  apiPost<AuthUser>("/api/v1/auth/login", credentials);

export const logout = () => apiPost<void>("/api/v1/auth/logout", {});

export const getCurrentUser = () => apiGet<AuthUser>("/api/v1/auth/me");
