import React from "react";
import { LectureWorkspace } from "@/features/lecture-workspace/LectureWorkspace";

export default async function LecturePage({
  params,
  searchParams,
}: {
  params: Promise<{ lectureId: string }>;
  searchParams: Promise<{ step?: string | string[] }>;
}) {
  const { lectureId } = await params;
  const { step } = await searchParams;
  return <LectureWorkspace lectureId={lectureId} startAtOutline={step === "outline"} />;
}
