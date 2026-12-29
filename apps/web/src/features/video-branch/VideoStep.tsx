"use client";

/** Màn hình Video: chọn cách xuất, làm video, rồi xem, tải và gửi link cho học sinh. */
import React, { useEffect, useMemo, useState } from "react";
import {
  DEFAULT_RENDER_OPTIONS,
  ResponsiveSlideViewport,
  type Lecture,
  type RenderOptions,
  type VideoCustomization,
} from "@lecture/design-system";
import { useCostConfirm } from "@/features/cost-confirm/use-cost-confirm";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { uncheckedSlides } from "@/features/presenter/presenting";
import { SlideThumbnailPreview } from "@/features/slide-studio/SlideThumbnailPreview";
import {
  createVideo,
  disableShare,
  downloadVideo,
  enableShare,
  getEstimate,
  getLecture,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { saveFile } from "@/lib/download";
import { renderFormulaHtml } from "@/lib/formula";
import { useAction } from "@/lib/use-action";
import { useFreshImages } from "@/lib/use-fresh-images";
import { Alert, Button, EditorColumns } from "@/ui";
import { applyEdits } from "./narration-draft";
import { saveNarration } from "./save-narration";
import { allSlidesHidden, buildPreviewDeck } from "./scene-plan";
import { ScenePreview } from "./ScenePreview";
import { ShareVideo } from "./ShareVideo";
import type { NarrationDraft } from "./use-narration-draft";
import { useSceneAudio } from "./use-scene-audio";
import { VideoOptions, voiceSummary } from "./VideoOptions";
import { VideoPlayer } from "./VideoPlayer";
import { revoicedSlides, videoIsCurrent } from "./video-plan";

export function VideoStep({
  state,
  lecture,
  draft,
  options,
  onOptionsChange,
  onOpenNarration,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: NarrationDraft;
  /** Giữ ở LectureWorkspace vì màn hình Lời đọc dùng chung. */
  options: VideoCustomization;
  onOptionsChange: (options: VideoCustomization) => void;
  /** Mở màn hình Lời đọc, đúng cảnh cần xem nếu có. */
  onOpenNarration: (slideId?: string) => void;
}) {
  const { token, refreshUser } = useAuth();
  const renderImage = useFreshImages(state.refreshImages);
  const [videoCost, setVideoCost] = useState<number | null>(null);
  const { busy, error, run } = useAction();
  const { runPaid, costDialog } = useCostConfirm();

  const deck = lecture.deck;
  const { voice, speech_rate } = options;
  const latestVideoId = lecture.latest_video?.job_id ?? null;
  const videoUrl = lecture.latest_video?.video_url ?? null;

  const sceneAudio = useSceneAudio({
    token,
    lectureId: lecture.id,
    contentVersion: lecture.content_version,
    voice,
    speechRate: speech_rate,
    // Có video rồi thì phát video đó, không cần giọng của bản xem trước.
    enabled: Boolean(deck) && !videoUrl,
  });

  useEffect(() => {
    let ignore = false;
    getEstimate(token, lecture.id, { voice, speech_rate })
      .then((estimate) => !ignore && setVideoCost(estimate.video_cost))
      .catch(() => !ignore && setVideoCost(null));
    return () => {
      ignore = true;
    };
  }, [token, lecture.id, lecture.content_version, latestVideoId, voice, speech_rate]);

  const slides = useMemo(
    () => (deck ? applyEdits(deck.slides, draft.edits) : []),
    [deck, draft.edits]
  );
  const previewDeck = useMemo(
    () =>
      deck
        ? buildPreviewDeck(
            { ...deck, slides },
            sceneAudio.audioBySlideId,
            speech_rate,
            Object.keys(draft.edits)
          )
        : null,
    [deck, slides, sceneAudio.audioBySlideId, speech_rate, draft.edits]
  );
  const slideRenderOptions = lecture.render_options?.slide ?? DEFAULT_RENDER_OPTIONS.slide;
  const previewOptions = useMemo<RenderOptions>(
    () => ({ slide: slideRenderOptions, video: options }),
    [slideRenderOptions, options]
  );

  if (!deck || !previewDeck) {
    return <p className="p-4 text-sm text-fg-muted">Bài này chưa có slide.</p>;
  }

  const conflicted = draft.conflictedIds.length > 0 && !busy;
  const unready = [...lecture.missing_narration_slide_ids, ...lecture.stale_narration_slide_ids];
  const allHidden = allSlidesHidden(slides);
  const isCurrent = videoIsCurrent({
    hasVideo: Boolean(lecture.latest_video),
    outdated: lecture.video_outdated,
    hasUnsavedNarration: draft.edited,
    options,
    builtOptions: lecture.render_options?.video ?? DEFAULT_RENDER_OPTIONS.video,
  });
  const canBuild =
    !allHidden &&
    unready.length === 0 &&
    lecture.active_run === null &&
    !busy &&
    !conflicted &&
    !isCurrent;
  /** Việc phải làm ở màn hình Lời đọc trước khi làm video được. */
  const blocker = allHidden
    ? { text: "Tất cả slide đang bị ẩn khỏi video.", slideId: slides[0]?.slide_id }
    : conflicted
      ? { text: "Lời đọc đã được đổi ở nơi khác, bạn cần chọn bản để giữ.", slideId: draft.conflictedIds[0] }
      : unready.length > 0
        ? { text: `Còn ${unready.length} slide thiếu lời đọc hoặc lời đọc đã cũ.`, slideId: unready[0] }
        : null;

  // Lưu rồi mới hỏi phí, vì lời đọc vừa sửa cũng tính vào phí.
  const build = () =>
    run(async () => {
      if (draft.edited) await saveNarration(token, state, lecture, draft);
      await runPaid({
        title: videoUrl ? "Cập nhật video" : "Làm video",
        quote: async () => {
          const estimate = await getEstimate(token, lecture.id, options);
          const revoiced = revoicedSlides(slides, estimate.video_update);
          const unchecked = uncheckedSlides(deck);
          const hasDetails = estimate.video_update !== null || unchecked.length > 0;
          const details = hasDetails ? (
            <div className="space-y-2 text-sm">
              {estimate.video_update && (
                <>
                  {revoiced.length > 0 ? (
                    <div>
                      <p>Đọc lại giọng {revoiced.length} slide:</p>
                      <ul className="mt-1 list-disc space-y-0.5 pl-5">
                        {revoiced.map((slide) => (
                          <li key={slide.slide_number}>
                            Slide {slide.slide_number}: {slide.title}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : (
                    <p>Không slide nào phải đọc lại giọng.</p>
                  )}
                  <p>Hình của cả video được dựng lại.</p>
                </>
              )}
              {unchecked.length > 0 && (
                <p className="text-fg-muted">
                  Slide {unchecked.join(", ")} còn cần kiểm tra nội dung.
                </p>
              )}
            </div>
          ) : undefined;
          return { cost: estimate.video_cost, details };
        },
        start: (expected_cost) =>
          createVideo(token, lecture.id, { ...options, expected_cost }),
      });
      await state.reload();
      refreshUser();
    });

  const changeShare = (enabled: boolean) =>
    run(async () => {
      if (enabled) await enableShare(token, lecture.id);
      else await disableShare(token, lecture.id);
      await state.reload();
    });

  const download = () =>
    run(async () => saveFile(await downloadVideo(token, lecture.id), `${lecture.title}.mp4`));

  // Chỉ lấy URL, không ghi đè bài đang mở để khỏi đụng lượt lưu đang chạy.
  const getFreshVideoUrl = async () =>
    (await getLecture(token, lecture.id)).latest_video?.video_url ?? null;

  return (
    <>
      <EditorColumns
        fit
        settings={
          <div className="space-y-5 border-t border-border p-4 lg:border-t-0 lg:p-0">
            {videoUrl && (
              <ShareVideo
                shareToken={lecture.share_token}
                primary={isCurrent}
                onShareChange={changeShare}
                onDownload={download}
              />
            )}
            <section className="space-y-3">
              <h2 className="text-sm font-semibold text-fg">Tùy chọn video</h2>
              <VideoOptions options={options} onChange={onOptionsChange} />
              <div className="text-sm">
                <p className="font-medium text-fg-secondary">Giọng đọc</p>
                <p className="text-fg">
                  {voiceSummary(options)}.{" "}
                  <button
                    type="button"
                    className="cursor-pointer font-medium text-brand-text underline"
                    onClick={() => onOpenNarration()}
                  >
                    Đổi giọng
                  </button>
                </p>
              </div>
            </section>
            {blocker && (
              <Alert variant="warning">
                <p>{blocker.text}</p>
                <Button
                  type="button"
                  size="sm"
                  className="mt-2"
                  onClick={() => onOpenNarration(blocker.slideId)}
                >
                  Sang Lời đọc
                </Button>
              </Alert>
            )}
            {!isCurrent && (
              <Button
                type="button"
                className="w-full"
                variant={blocker ? "secondary" : "primary"}
                disabled={!canBuild}
                onClick={build}
              >
                {videoUrl ? "Cập nhật video" : "Làm video"}
                {videoCost !== null && ` (${videoCost} credit)`}
              </Button>
            )}
          </div>
        }
      >
        {error && <Alert variant="danger">{error}</Alert>}
        {videoUrl ? (
          <>
            {!isCurrent && (
              <p className="text-sm text-fg-secondary">
                {lecture.video_outdated || draft.edited
                  ? "Video này là bản cũ: slide hoặc lời đọc đã đổi sau khi làm."
                  : "Bạn đã đổi tùy chọn. Bấm Cập nhật video để áp dụng."}
              </p>
            )}
            <VideoPlayer
              key={latestVideoId}
              initialUrl={videoUrl}
              getFreshUrl={getFreshVideoUrl}
              chapters={lecture.latest_video?.chapters ?? []}
            />
          </>
        ) : allHidden ? (
          <Alert variant="warning">Không có cảnh nào để xem trước.</Alert>
        ) : (
          <>
            {!sceneAudio.loading && previewDeck.slides.some((slide) => !slide.audio_url) && (
              <p className="text-sm text-fg-secondary">
                Bản xem trước. Cảnh chưa có giọng đọc thì chạy không tiếng.
              </p>
            )}
            <ScenePreview
              deck={previewDeck}
              options={previewOptions}
              onBeforePlay={sceneAudio.refreshIfStale}
              renderPoster={(slideId) => {
                const slide = slides.find((item) => item.slide_id === slideId);
                return slide ? (
                  <ResponsiveSlideViewport
                    slide={slide}
                    deck={deck}
                    totalSlides={slides.length}
                    showCitations={slideRenderOptions.show_citations}
                    renderImage={renderImage}
                    renderFormulaHtml={renderFormulaHtml}
                  />
                ) : null;
              }}
              renderThumbnail={(slideId) => {
                const slide = slides.find((item) => item.slide_id === slideId);
                return slide ? (
                  <SlideThumbnailPreview
                    slide={slide}
                    deck={deck}
                    totalSlides={slides.length}
                    showCitations={slideRenderOptions.show_citations}
                    renderImage={renderImage}
                    renderFormulaHtml={renderFormulaHtml}
                  />
                ) : null;
              }}
            />
          </>
        )}
      </EditorColumns>
      {costDialog}
    </>
  );
}
