"use client";

/** Điều hướng từ đường dẫn gốc /lectures/[lectureId] sang màn hình mặc định phù hợp. */
import { useRouter } from "next/navigation";
import { useContext, useEffect } from "react";
import { LectureWorkspaceContext } from "./LectureWorkspace";
import { defaultScreen, screenPath } from "./screens";

export function LectureRedirect({
  legacyStep,
}: {
  legacyStep?: string | string[];
}) {
  const router = useRouter();
  const { lecture } = useContext(LectureWorkspaceContext);

  useEffect(() => {
    if (!lecture) return;
    router.replace(screenPath(lecture.id, defaultScreen(lecture, legacyStep)));
  }, [lecture, legacyStep, router]);

  return null;
}
