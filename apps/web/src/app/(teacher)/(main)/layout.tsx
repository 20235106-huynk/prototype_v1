"use client";

import React from "react";
import { usePathname } from "next/navigation";
import { containerWidthClass, isLecturePath } from "@/features/lecture-workspace/screens";
import { TopBar } from "@/features/top-bar/TopBar";

export default function MainLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isNewLecture = /^\/lectures\/new(?:\/|$)/.test(pathname ?? "");

  if (isLecturePath(pathname) || isNewLecture) return <>{children}</>;

  return (
    <>
      <TopBar />
      <main
        className={`mx-auto ${containerWidthClass(pathname)} space-y-6 px-4 py-6 sm:px-6 lg:px-8`}
      >
        {children}
      </main>
    </>
  );
}
