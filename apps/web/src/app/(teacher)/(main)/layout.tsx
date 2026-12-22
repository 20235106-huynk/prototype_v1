import React from "react";
import { TopBar } from "@/features/top-bar/TopBar";

export default function MainLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <TopBar />
      {children}
    </main>
  );
}
