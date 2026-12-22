"use client";

import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { APIError } from "@/services/api";
import {
  AuthUser,
  getCurrentUser,
  LoginCredentials,
  login as loginRequest,
  logout as logoutRequest,
} from "@/services/auth";

type AuthStatus = "loading" | "authenticated" | "unauthenticated" | "error";

interface AuthContextValue {
  user: AuthUser | null;
  status: AuthStatus;
  refresh: () => Promise<void>;
  login: (credentials: LoginCredentials) => Promise<AuthUser>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");
  const requestId = useRef(0);

  const refresh = useCallback(async () => {
    const activeRequest = ++requestId.current;
    setStatus("loading");
    try {
      const currentUser = await getCurrentUser();
      if (activeRequest !== requestId.current) return;
      setUser(currentUser);
      setStatus("authenticated");
    } catch (error) {
      if (activeRequest !== requestId.current) return;
      setUser(null);
      setStatus(error instanceof APIError && error.status === 401 ? "unauthenticated" : "error");
    }
  }, []);

  useEffect(() => {
    const activeRequest = ++requestId.current;
    let active = true;
    getCurrentUser()
      .then((currentUser) => {
        if (!active || activeRequest !== requestId.current) return;
        setUser(currentUser);
        setStatus("authenticated");
      })
      .catch((error: unknown) => {
        if (!active || activeRequest !== requestId.current) return;
        setUser(null);
        setStatus(error instanceof APIError && error.status === 401 ? "unauthenticated" : "error");
      });
    const onUnauthorized = () => {
      const currentRequest = ++requestId.current;
      setStatus("loading");
      getCurrentUser()
        .then((currentUser) => {
          if (currentRequest !== requestId.current) return;
          setUser(currentUser);
          setStatus("authenticated");
        })
        .catch((error: unknown) => {
          if (currentRequest !== requestId.current) return;
          setUser(null);
          setStatus(error instanceof APIError && error.status === 401 ? "unauthenticated" : "error");
        });
    };
    window.addEventListener("gridwise:unauthorized", onUnauthorized);
    return () => {
      active = false;
      window.removeEventListener("gridwise:unauthorized", onUnauthorized);
    };
  }, []);

  const login = useCallback(async (credentials: LoginCredentials) => {
    const activeRequest = ++requestId.current;
    const authenticatedUser = await loginRequest(credentials);
    if (activeRequest !== requestId.current) return authenticatedUser;
    setUser(authenticatedUser);
    setStatus("authenticated");
    return authenticatedUser;
  }, []);

  const logout = useCallback(async () => {
    const activeRequest = ++requestId.current;
    await logoutRequest();
    if (activeRequest !== requestId.current) return;
    setUser(null);
    setStatus("unauthenticated");
  }, []);

  const value = useMemo(
    () => ({ user, status, refresh, login, logout }),
    [user, status, refresh, login, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
