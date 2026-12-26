"use client";

/** Đăng nhập dùng chung cho các trang của giáo viên. Trang của học sinh không dùng file này. */
import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { User } from "@lecture/design-system";
import { errorMessage, getMe, login } from "@/lib/api";
import { clearStoredTokens, configureAuthHandlers } from "@/lib/api/client";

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
    clearStoredTokens();
    setToken("");
    setUser(null);
  }, []);

  useEffect(() => {
    configureAuthHandlers({
      onRefreshed: (accessToken) => setToken(accessToken),
      onExpired: () => {
        setToken("");
        setUser(null);
      },
    });
    return () => configureAuthHandlers({});
  }, []);

  useEffect(() => {
    const saved = localStorage.getItem("access_token");
    const savedRefresh = localStorage.getItem("refresh_token");
    if (!saved && !savedRefresh) {
      setReady(true);
      return;
    }
    const initialToken = saved || "";
    getMe(initialToken)
      .then((me) => {
        const latest = localStorage.getItem("access_token") || initialToken;
        setToken(latest);
        setUser(me);
      })
      .catch(signOut)
      .finally(() => setReady(true));
  }, [signOut]);

  async function signIn(email: string, password: string) {
    setError("");
    try {
      const res = await login(email, password);
      localStorage.setItem("access_token", res.access_token);
      localStorage.setItem("refresh_token", res.refresh_token);
      const me = await getMe(res.access_token);
      setToken(res.access_token);
      setUser(me);
    } catch (err) {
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
