/** Trang trình chiếu của một bài giảng. */
import React from "react";
import { PresentScreen } from "@/features/presenter/PresentScreen";

export default async function PresentPage({ params }: { params: Promise<{ lectureId: string }> }) {
  const { lectureId } = await params;
  return <PresentScreen lectureId={lectureId} />;
}
