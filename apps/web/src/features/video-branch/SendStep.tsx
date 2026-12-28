"use client";

/** Bước Gửi học sinh: duyệt lời đọc, chọn giọng, làm video và chia sẻ. */
import React, { useEffect, useState } from "react";
import {
  DEFAULT_RENDER_OPTIONS,
  type Lecture,
  type NarrationPayload,
} from "@lecture/design-system";
import { useCostConfirm } from "@/features/cost-confirm/use-cost-confirm";
import { isVersionConflict } from "@/features/create-lecture/use-draft";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { writingNarration } from "@/features/lecture-workspace/writing";
import { uncheckedSlides } from "@/features/presenter/presenting";
import { toSaveDeckPayload } from "@/features/slide-studio/save-payload";
import {
  createVideo,
  disableShare,
  downloadVideo,
  enableShare,
  getEstimate,
  getLecture,
  previewNarration,
  saveDeck,
  writeNarration,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { saveFile } from "@/lib/download";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Card, CardContent } from "@/ui";
import { NarrationReview } from "./NarrationReview";
import { applyEdits } from "./narration-draft";
import type { NarrationDraft } from "./use-narration-draft";
import { VideoOptions } from "./VideoOptions";
import { VideoPanel } from "./VideoPanel";
import { pendingNarration, revoicedSlides, videoIsCurrent } from "./video-plan";

export function SendStep({
  state,
  lecture,
  draft,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: NarrationDraft;
}) {
  const { token, refreshUser } = useAuth();
  const [options, setOptions] = useState(
    lecture.render_options?.video ?? DEFAULT_RENDER_OPTIONS.video
  );
  const [audioUrl, setAudioUrl] = useState("");
  const [audioExpired, setAudioExpired] = useState(false);
  const [videoCost, setVideoCost] = useState<number | null>(null);
  const { busy, error, run } = useAction();
  const { runPaid, costDialog } = useCostConfirm();

  // Đổi giọng, tốc độ hay lưu slide đều làm đổi phí cập nhật video. Chờ một nhịp vì thanh kéo
  // tốc độ đổi liên tục.
  const { voice, speech_rate } = options;
  const latestVideoId = lecture.latest_video?.job_id;
  useEffect(() => {
    let ignore = false;
    const timer = setTimeout(() => {
      getEstimate(token, lecture.id, { voice, speech_rate })
        .then((estimate) => !ignore && setVideoCost(estimate.video_cost))
        .catch(() => !ignore && setVideoCost(null));
    }, 300);
    return () => {
      ignore = true;
      clearTimeout(timer);
    };
  }, [token, lecture.id, lecture.content_version, latestVideoId, voice, speech_rate]);

  const deck = lecture.deck;
  if (!deck) return <p className="text-sm text-fg-muted">Bài này chưa có slide.</p>;

  const slides = applyEdits(deck.slides, draft.edits);
  const dirty = draft.edited;
  // Không hiện cảnh báo khi đang lưu vì SSE có thể trả về deck mới trước câu trả lời của lệnh lưu.
  const conflicted = draft.conflictedIds.length > 0 && !busy;
  const conflictedTitles = deck.slides
    .filter((s) => draft.conflictedIds.includes(s.slide_id))
    .map((s) => s.title);
  const unready = [
    ...lecture.missing_narration_slide_ids,
    ...lecture.stale_narration_slide_ids,
  ];
  const { waiting, aiWillWrite } = pendingNarration(
    slides,
    lecture.stale_narration_slide_ids,
    Object.keys(draft.edits)
  );
  const isCurrent = videoIsCurrent({
    hasVideo: Boolean(lecture.latest_video),
    outdated: lecture.video_outdated,
    hasUnsavedNarration: dirty,
    options,
    builtOptions: lecture.render_options?.video ?? DEFAULT_RENDER_OPTIONS.video,
  });
  const aiBusy = lecture.active_run !== null;

  const saveEdits = async (confirmedSlideId?: string) => {
    const sent = draft.edits;
    const nextSlides = applyEdits(deck.slides, sent);
    const payload = toSaveDeckPayload(
      { ...deck, slides: nextSlides },
      lecture.content_version,
      confirmedSlideId
    );
    try {
      const result = await saveDeck(token, lecture.id, payload);
      state.setLecture(result);
      draft.saved(sent, result);
    } catch (err) {
      // Tải bản mới để hiện hai lựa chọn; chữ đang sửa vẫn nằm trong bản nháp.
      if (isVersionConflict(err)) {
        await state.reload();
      }
      throw err;
    }
  };

  const saveFirst = async () => {
    if (!dirty) return;
    await saveEdits();
  };

  const confirmNarration = (slideId: string) => run(() => saveEdits(slideId));

  const writeScripts = (payload: NarrationPayload, shownCost?: number) =>
    run(async () => {
      await saveFirst();
      await runPaid({
        title: "Viết lời đọc",
        shownCost,
        quote: async () => (await getEstimate(token, lecture.id)).narration_cost,
        start: (expected_cost) =>
          writeNarration(token, lecture.id, { ...payload, expected_cost }),
      });
      await state.reload();
      refreshUser();
    });

  // Lưu rồi mới hỏi phí, vì lời đọc vừa sửa cũng tính vào phí.
  const build = () =>
    run(async () => {
      await saveFirst();
      await runPaid({
        title: lecture.latest_video?.video_url ? "Cập nhật video" : "Làm video",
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

  const preview = (slideId: string) =>
    run(async () => {
      await saveFirst();
      try {
        await runPaid({
          title: "Nghe thử lời đọc",
          shownCost: state.estimate?.preview_cost,
          quote: async () => (await getEstimate(token, lecture.id)).preview_cost,
          start: async (expected_cost) => {
            const result = await previewNarration(token, lecture.id, {
              slide_id: slideId,
              voice: options.voice,
              speech_rate: options.speech_rate,
              expected_cost,
            });
            setAudioUrl(result.audio_url);
            setAudioExpired(false);
          },
        });
      } finally {
        // Mỗi lượt nghe làm đổi số lượt miễn phí và số dư; lỗi (402...) thì số đang hiện cũng cũ.
        state.refreshEstimate();
        refreshUser();
      }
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

  const previewsLeft =
    state.estimate?.daily_free_remaining.narration_previews ?? lecture.narration_previews_left;
  const narrationRunsLeft = state.estimate?.daily_free_remaining.narration_runs;
  const narrationCost = state.estimate?.narration_cost ?? 0;
  const previewCost = state.estimate?.preview_cost ?? 0;

  return (
    <div className="space-y-4">
      {error && <Alert variant="danger">{error}</Alert>}
      {conflicted && (
        <Alert variant="warning" title="Lời đọc đã được đổi ở nơi khác">
          <p>
            Trong lúc bạn sửa, lời đọc đã thay đổi ở nơi khác ({conflictedTitles.join(", ")}). Phần
            bạn đang sửa vẫn còn ở dưới và chưa được lưu.
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button type="button" size="sm" onClick={draft.keep}>
              Giữ bản đang sửa
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={draft.discardConflicted}>
              Bỏ, xem bản mới
            </Button>
          </div>
        </Alert>
      )}
      <Card>
        <CardContent className="space-y-4">
          <p className="text-sm">
            Lời đọc là lời giảng trong video. Viết lời đọc và nghe thử miễn phí trong hạn mức ngày
            của tài khoản
            {narrationRunsLeft !== undefined &&
              ` (còn ${narrationRunsLeft} lượt viết lời đọc miễn phí hôm nay)`}
            {narrationCost > 0 && `; lượt viết tiếp theo thu ${narrationCost} credit`}.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="secondary"
              disabled={aiBusy || busy || conflicted || aiWillWrite.length === 0}
              onClick={() => writeScripts({}, state.estimate?.narration_cost)}
            >
              Viết lời đọc cho slide thiếu hoặc đã cũ
              {narrationCost > 0 && ` (${narrationCost} credit)`}
            </Button>
            {aiWillWrite.length === 0 && (
              <span className="text-sm text-fg-muted">
                Không có slide nào cần AI viết lời đọc.
              </span>
            )}
          </div>
          <VideoOptions options={options} onChange={setOptions} />
          {audioUrl && (
            <audio
              src={audioUrl}
              controls
              autoPlay
              onError={() => {
                setAudioUrl("");
                setAudioExpired(true);
              }}
              className="w-full"
            />
          )}
          {audioExpired && (
            <Alert variant="warning">
              Đoạn nghe thử đã hết hạn. Bạn bấm Nghe thử để nghe lại; lời đọc chưa đổi thì không mất
              phí.
            </Alert>
          )}
          <fieldset disabled={writingNarration(lecture)} className="space-y-4">
            <NarrationReview
              slides={slides}
              outdatedSlideIds={lecture.stale_narration_slide_ids}
              waitingSlideIds={waiting}
              symbolSlideIds={lecture.symbol_narration_slide_ids}
              onChange={draft.change}
              onPreview={preview}
              onRewrite={(slideId) => writeScripts({ overwrite_slide_ids: [slideId] })}
              onConfirm={confirmNarration}
              rewriteDisabled={aiBusy || busy || conflicted}
              previewDisabled={busy || conflicted}
              confirmDisabled={busy || conflicted}
              previewsLeft={previewsLeft}
              previewCost={previewCost}
            />
            <Button
              type="button"
              loading={busy}
              disabled={!dirty || conflicted || busy}
              onClick={() => run(saveFirst)}
            >
              Lưu lời đọc
            </Button>
          </fieldset>
        </CardContent>
      </Card>

      {unready.length > 0 && (
        <p className="text-sm text-fg-muted">
          Còn {unready.length} slide thiếu lời đọc hoặc lời đọc đã cũ nên chưa làm video được.
        </p>
      )}
      <VideoPanel
        videoId={latestVideoId ?? null}
        videoUrl={lecture.latest_video?.video_url ?? null}
        getFreshVideoUrl={getFreshVideoUrl}
        videoOutdated={lecture.video_outdated}
        videoCurrent={isCurrent}
        shareToken={lecture.share_token}
        buildCost={videoCost}
        canBuild={unready.length === 0 && !aiBusy && !busy && !conflicted && !isCurrent}
        onBuild={build}
        onShareChange={changeShare}
        onDownload={download}
      />
      {costDialog}
    </div>
  );
}
