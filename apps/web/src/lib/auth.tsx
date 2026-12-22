"use client";

/** Đăng nhập dùng chung cho các trang của giáo viên. Trang của học sinh không dùng file này. */
import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { User } from "@lecture/design-system";
import { errorMessage, getMe, login } from "@/lib/api";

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

  // TODO(PR-FE-01): Xóa cả refresh_token khi đăng xuất.
  const signOut = useCallback(() => {
    localStorage.removeItem("access_token");
    setToken("");
    setUser(null);
  }, []);

  useEffect(() => {
    // TODO(PR-FE-01): Đọc và kiểm tra cả refresh_token khi mở lại trang.
    const saved = localStorage.getItem("access_token");
    if (!saved) {
      setReady(true);
      return;
    }
    getMe(saved)
      .then((me) => {
        setToken(saved);
        setUser(me);
      })
      .catch(signOut)
      .finally(() => setReady(true));
  }, [signOut]);

  async function signIn(email: string, password: string) {
    setError("");
    try {
      const res = await login(email, password);
      // TODO(PR-FE-01): Lưu thêm res.refresh_token.
      localStorage.setItem("access_token", res.access_token);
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
