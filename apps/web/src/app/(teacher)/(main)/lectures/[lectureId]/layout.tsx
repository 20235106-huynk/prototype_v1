import React from "react";
import { LectureWorkspace } from "@/features/lecture-workspace/LectureWorkspace";

export default async function LectureLayout({
  params,
  children,
}: {
  params: Promise<{ lectureId: string }>;
  children: React.ReactNode;
}) {
  const { lectureId } = await params;
  return <LectureWorkspace lectureId={lectureId}>{children}</LectureWorkspace>;
}
