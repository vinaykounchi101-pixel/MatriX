"use client";

import * as React from "react";

import { ApiClientError, matrixApiClient } from "@/lib/api/client";
import type { CurrentUserResponse } from "@/types/api";

export type AuthStatus =
  | "loading"
  | "authenticated"
  | "unauthenticated"
  | "expired";

interface AuthContextValue {
  status: AuthStatus;
  session: CurrentUserResponse | null;
  errorMessage: string | null;
  reloadSession: (organizationId?: string | null) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

function hasCsrfSessionCookie(): boolean {
  if (typeof document === "undefined" || !document.cookie) {
    return false;
  }
  return document.cookie
    .split(";")
    .some((part) => part.trim().startsWith("matrix_csrf_token="));
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = React.useState<AuthStatus>("loading");
  const [session, setSession] = React.useState<CurrentUserResponse | null>(null);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  const reloadSession = React.useCallback(
    async (organizationId?: string | null) => {
      setErrorMessage(null);
      try {
        const current = await matrixApiClient.getCurrentUser(organizationId);
        setSession(current);
        setStatus("authenticated");
      } catch (err) {
        if (err instanceof ApiClientError && err.status === 401) {
          const shouldAttemptRefresh =
            err.code === "TOKEN_EXPIRED" ||
            (err.code === "AUTHENTICATION_REQUIRED" && hasCsrfSessionCookie());
          if (shouldAttemptRefresh) {
            try {
              await matrixApiClient.refreshSession();
              const retried =
                await matrixApiClient.getCurrentUser(organizationId);
              setSession(retried);
              setStatus("authenticated");
              return;
            } catch {
              setSession(null);
              setStatus("expired");
              setErrorMessage("Your session expired. Please sign in again.");
              return;
            }
          }
          setSession(null);
          setStatus("unauthenticated");
          return;
        }
        setSession(null);
        setStatus("unauthenticated");
        if (err instanceof ApiClientError) {
          setErrorMessage(err.message);
        }
      }
    },
    []
  );

  const logout = React.useCallback(async () => {
    try {
      await matrixApiClient.logout();
    } finally {
      setSession(null);
      setStatus("unauthenticated");
      setErrorMessage(null);
    }
  }, []);

  React.useEffect(() => {
    void reloadSession();
  }, [reloadSession]);

  const value = React.useMemo<AuthContextValue>(
    () => ({
      status,
      session,
      errorMessage,
      reloadSession,
      logout,
    }),
    [status, session, errorMessage, reloadSession, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
