"use client";

/** Đăng nhập dùng chung cho các trang của giáo viên. Trang của học sinh không dùng file này. */
import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { User } from "@lecture/design-system";
import {
  accountOf,
  ApiError,
  clearSession,
  endSession,
  errorMessage,
  getAccessToken,
  getMe,
  login,
  logoutAll,
  onSessionRejected,
  saveSession,
  SESSION_CHANGED,
  SESSION_EXPIRED,
} from "@/lib/api";

interface AuthContextValue {
  /** false khi còn đang đọc phiên đã lưu. */
  ready: boolean;
  token: string;
  user: User | null;
  error: string;
  /** Có phiên đã lưu nhưng chưa kiểm tra được (mất mạng, máy chủ lỗi). */
  restoreError: string;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => void;
  signOutEverywhere: () => Promise<void>;
  /** Tải lại số credit. */
  refreshUser: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [restoreError, setRestoreError] = useState("");

  const signOut = useCallback(() => {
    endSession(token);
    setToken("");
    setUser(null);
    setError("");
    setRestoreError("");
  }, [token]);

  const signOutEverywhere = useCallback(async () => {
    await logoutAll(token);
    signOut();
  }, [token, signOut]);

  useEffect(() => {
    onSessionRejected(() => {
      setToken("");
      setUser(null);
      setError(SESSION_EXPIRED);
    });
    const saved = getAccessToken();
    if (!saved) {
      setReady(true);
      return;
    }
    getMe(saved)
      .then((me) => {
        // getMe có thể vừa làm mới token, còn tab khác có thể vừa đổi tài khoản.
        const latest = getAccessToken();
        if (accountOf(latest) !== me.id) return setRestoreError(SESSION_CHANGED);
        setToken(latest);
        setUser(me);
      })
      .catch((err) => {
        // Chỉ bỏ phiên khi máy chủ từ chối; lỗi mạng hay máy chủ thì giữ để thử lại.
        const rejected = err instanceof ApiError && (err.status === 401 || err.status === 403);
        if (!rejected) setRestoreError(errorMessage(err));
        else if (getAccessToken() === saved) clearSession();
      })
      .finally(() => setReady(true));
  }, []);

  async function signIn(email: string, password: string) {
    setError("");
    try {
      const res = await login(email, password);
      saveSession(res);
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
    <AuthContext.Provider
      value={{ ready, token, user, error, restoreError, signIn, signOut, signOutEverywhere, refreshUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth phải nằm trong AuthProvider");
  return value;
}
