"use client";

/** Chưa đăng nhập thì hiện màn đăng nhập thay cho nội dung trang. */
import React from "react";
import { useAuth } from "@/lib/auth";
import { LoginView } from "./LoginView";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const { ready, user, error, signIn } = useAuth();

  if (!ready) return <p className="p-8 text-center text-fg-muted">Đang tải...</p>;
  if (!user) {
    return (
      <main className="p-6">
        <LoginView onSubmit={signIn} error={error} />
      </main>
    );
  }
  return <>{children}</>;
}
