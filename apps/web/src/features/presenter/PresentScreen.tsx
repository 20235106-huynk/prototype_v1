"use client";

/** Tải bài giảng rồi mở màn hình đứng lớp. */
import Link from "next/link";
import React, { useEffect, useState } from "react";
import type { Lecture } from "@lecture/design-system";
import { getLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert } from "@/ui";
import { PresenterView } from "./PresenterView";

export function PresentScreen({ lectureId }: { lectureId: string }) {
  const { token } = useAuth();
  const [lecture, setLecture] = useState<Lecture | null>(null);
  const [slideIndex, setSlideIndex] = useState(0);
  const { error, run } = useAction();

  useEffect(() => {
    run(async () => setLecture(await getLecture(token, lectureId)));
  }, [run, token, lectureId]);

  return (
    <main className="space-y-3 p-4">
      <Link href={`/lectures/${lectureId}`} className="text-sm text-brand-text hover:underline">
        Quay lại bài giảng
      </Link>
      {error && <Alert variant="danger">{error}</Alert>}
      {lecture?.deck && (
        <PresenterView
          deck={lecture.deck}
          slideIndex={slideIndex}
          onSlideIndexChange={setSlideIndex}
        />
      )}
      {lecture && !lecture.deck && <p>Bài này chưa có slide.</p>}
    </main>
  );
}
