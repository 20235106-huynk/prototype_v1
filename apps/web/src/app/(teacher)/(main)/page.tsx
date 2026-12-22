import Link from "next/link";
import React from "react";
import { LectureLibrary } from "@/features/lecture-history/LectureLibrary";
import { PackSection } from "@/features/subject-packs/PackSection";

export default function HomePage() {
  return (
    <>
      <div className="flex flex-wrap items-center gap-4">
        <Link
          href="/lectures/new"
          className="rounded-xl bg-brand px-6 py-2.5 text-sm font-semibold text-fg-on-brand hover:bg-brand-hover"
        >
          Tạo bài mới
        </Link>
        <Link href="/curricula" className="text-sm text-brand-text hover:underline">
          Chương trình của tôi
        </Link>
      </div>
      <LectureLibrary />
      <PackSection />
    </>
  );
}
