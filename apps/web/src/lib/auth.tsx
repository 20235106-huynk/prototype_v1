"use client";

/** Đăng nhập dùng chung cho các trang của giáo viên. Trang của học sinh không dùng file này. */
import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { User } from "@lecture/design-system";
import {
  ApiError,
  clearAuthTokens,
  configureAuthHandlers,
  errorMessage,
  getMe,
  getStoredAccessToken,
  getStoredRefreshToken,
  login,
  refreshAccessToken,
  storeAuthTokens,
} from "@/lib/api";

interface AuthContextValue {
  /** false khi còn đang đọc phiên đã lưu. */
  ready: boolean;
  token: string;
  user: User | null;
  error: string;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => void;
  /** Tải lại số credit. */
  refreshUser: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");

  const signOut = useCallback(() => {
    clearAuthTokens();
    setToken("");
    setUser(null);
    setError("");
  }, []);

  useEffect(() => {
    return configureAuthHandlers({
      onTokensRefreshed: (nextAccess) => setToken(nextAccess),
      onAuthFailure: signOut,
    });
  }, [signOut]);

  useEffect(() => {
    let cancelled = false;

    async function restoreSession() {
      const savedAccess = getStoredAccessToken();
      const savedRefresh = getStoredRefreshToken();
      if (!savedAccess && !savedRefresh) {
        if (!cancelled) setReady(true);
        return;
      }

      try {
        const initialToken = savedAccess || (await refreshAccessToken());
        if (!initialToken) {
          if (!cancelled) signOut();
          return;
        }
        const me = await getMe(initialToken);
        if (cancelled) return;
        setToken(getStoredAccessToken() ?? initialToken);
        setUser(me);
      } catch (err) {
        if (cancelled) return;
        if (!(err instanceof ApiError) || (err.status !== 0 && err.status < 500)) {
          signOut();
        }
      } finally {
        if (!cancelled) setReady(true);
      }
    }

    void restoreSession();
    return () => {
      cancelled = true;
    };
  }, [signOut]);

  async function signIn(email: string, password: string) {
    setError("");
    try {
      const res = await login(email, password);
      storeAuthTokens(res.access_token, res.refresh_token);
      const me = await getMe(res.access_token);
      setToken(getStoredAccessToken() ?? res.access_token);
      setUser(me);
    } catch (err) {
      clearAuthTokens();
      setError(errorMessage(err));
    }
  }

  const refreshUser = useCallback(() => {
    if (token) getMe(token).then(setUser).catch(() => {});
  }, [token]);

  return (
    <AuthContext.Provider value={{ ready, token, user, error, signIn, signOut, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth phải nằm trong AuthProvider");
  return value;
}
