"use client";

import React from "react";
import { usePathname } from "next/navigation";
import { containerWidthClass } from "@/features/lecture-workspace/screens";
import { TopBar } from "@/features/top-bar/TopBar";

export default function MainLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  return (
    <main
      className={`mx-auto ${containerWidthClass(pathname)} space-y-6 px-4 py-8 sm:px-6 lg:px-8`}
    >
      <TopBar />
      {children}
    </main>
  );
}
