import React from "react";
import { AuthGate } from "@/features/auth/AuthGate";
import { AuthProvider } from "@/lib/auth";

export default function TeacherLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <AuthGate>{children}</AuthGate>
    </AuthProvider>
  );
}
