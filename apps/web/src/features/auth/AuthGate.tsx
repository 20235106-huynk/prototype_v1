"use client";

/** Chưa đăng nhập thì hiện màn đăng nhập thay cho nội dung trang. */
import React from "react";
import { useAuth } from "@/lib/auth";
import { Alert, Button } from "@/ui";
import { LoginView } from "./LoginView";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const { ready, user, error, restoreError, signIn } = useAuth();

  if (!ready) return <p className="p-8 text-center text-fg-muted">Đang tải...</p>;
  if (!user && restoreError) {
    return (
      <main className="mx-auto max-w-md p-6">
        <Alert variant="warning" title="Chưa mở được phiên đăng nhập">
          <p>{restoreError}</p>
          <Button type="button" size="sm" className="mt-2" onClick={() => window.location.reload()}>
            Thử lại
          </Button>
        </Alert>
      </main>
    );
  }
  if (!user) {
    return (
      <main className="p-6">
        <LoginView onSubmit={signIn} error={error} />
      </main>
    );
  }
  return <>{children}</>;
}
