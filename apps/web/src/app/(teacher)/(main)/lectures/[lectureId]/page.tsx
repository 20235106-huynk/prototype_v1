import React from "react";
import { LectureWorkspace } from "@/features/lecture-workspace/LectureWorkspace";

export default async function LecturePage({ params }: { params: Promise<{ lectureId: string }> }) {
  const { lectureId } = await params;
  return <LectureWorkspace lectureId={lectureId} />;
}
