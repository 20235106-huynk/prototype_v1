"use client";

/** Tải bài giảng rồi mở màn hình đứng lớp. */
import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import type { Lecture } from "@lecture/design-system";
import { getLecture } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { replaceImageUrls } from "@/lib/media-urls";
import { useAction } from "@/lib/use-action";
import { useFreshImages } from "@/lib/use-fresh-images";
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

  const refreshImages = useCallback(async () => {
    const fresh = await getLecture(token, lectureId);
    setLecture((prev) => replaceImageUrls(prev, fresh));
  }, [token, lectureId]);

  const renderImage = useFreshImages(refreshImages);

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
          renderImage={renderImage}
        />
      )}
      {lecture && !lecture.deck && <p>Bài này chưa có slide.</p>}
    </main>
  );
}
