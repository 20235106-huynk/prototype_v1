/** Màn hình chiếu cho học sinh (cửa sổ thứ hai). */
import React from "react";
import { AudienceScreen } from "@/features/presenter/AudienceScreen";

export default async function AudienceScreenPage({
  params,
}: {
  params: Promise<{ lectureId: string }>;
}) {
  const { lectureId } = await params;
  return <AudienceScreen lectureId={lectureId} />;
}
