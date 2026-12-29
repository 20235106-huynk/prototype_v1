import React from "react";
import { LectureRedirect } from "@/features/lecture-workspace/LectureRedirect";

export default async function LecturePage({
  searchParams,
}: {
  searchParams: Promise<{ step?: string | string[] }>;
}) {
  const { step } = await searchParams;
  return <LectureRedirect legacyStep={step} />;
}
