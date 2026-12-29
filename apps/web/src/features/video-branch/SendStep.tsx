"use client";

/** Bước Video: trình sửa video ba cột theo cảnh, xem trước, chỉnh lời đọc, tạo video và chia sẻ. */
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  DEFAULT_RENDER_OPTIONS,
  ResponsiveSlideViewport,
  type Lecture,
  type NarrationPayload,
  type NarrationPreviewTrial,
  type Pronunciation,
  type RenderOptions,
  type SlideSpec,
} from "@lecture/design-system";
import { useCostConfirm } from "@/features/cost-confirm/use-cost-confirm";
import { isVersionConflict } from "@/features/create-lecture/use-draft";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { writingNarration } from "@/features/lecture-workspace/writing";
import { uncheckedSlides } from "@/features/presenter/presenting";
import { InspectorDrawer } from "@/features/slide-studio/InspectorDrawer";
import { toSaveDeckPayload } from "@/features/slide-studio/save-payload";
import {
  createPronunciation,
  createVideo,
  disableShare,
  downloadVideo,
  enableShare,
  getEstimate,
  getLecture,
  listPronunciations,
  previewNarration,
  saveDeck,
  updatePronunciation,
  writeNarration,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { saveFile } from "@/lib/download";
import { renderFormulaHtml } from "@/lib/formula";
import { useAction } from "@/lib/use-action";
import { useFreshImages } from "@/lib/use-fresh-images";
import { Alert, Button, EditorColumns } from "@/ui";
import { applyEdits } from "./narration-draft";
import {
  allSlidesHidden,
  buildPreviewDeck,
  canSeekPreviewToSlide,
  resolveSelectedSlideId,
  shouldSyncSelectionFromPlayback,
} from "./scene-plan";
import { SceneList } from "./SceneList";
import { SceneNarration } from "./SceneNarration";
import { ScenePreview, type ScenePreviewHandle } from "./ScenePreview";
import { SceneSettings } from "./SceneSettings";
import type { NarrationDraft } from "./use-narration-draft";
import { useSceneAudio } from "./use-scene-audio";
import { VideoOptions } from "./VideoOptions";
import { BuildVideoButton, VideoPanel } from "./VideoPanel";
import { pendingNarration, revoicedSlides, videoIsCurrent } from "./video-plan";

export function SendStep({
  state,
  lecture,
  draft,
  onEditSlide,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: NarrationDraft;
  onEditSlide?: (slideId: string) => void;
}) {
  const { token, refreshUser } = useAuth();
  const renderImage = useFreshImages(state.refreshImages);
  const [options, setOptions] = useState(
    lecture.render_options?.video ?? DEFAULT_RENDER_OPTIONS.video
  );
  const [trialAudio, setTrialAudio] = useState<{
    slideId: string;
    slideNumber: number;
    url: string;
    trialTerm?: string;
  } | null>(null);
  const [pronunciations, setPronunciations] = useState<Pronunciation[]>([]);
  const [pronunciationVersion, setPronunciationVersion] = useState(0);
  const [audioExpired, setAudioExpired] = useState(false);
  const [videoCost, setVideoCost] = useState<number | null>(null);
  const [selectedSlideId, setSelectedSlideId] = useState<string | null>(
    lecture.deck?.slides[0]?.slide_id ?? null
  );
  const [drawerOpen, setDrawerOpen] = useState(false);
  const drawerTriggerRef = useRef<HTMLButtonElement | null>(null);
  const previewHandleRef = useRef<ScenePreviewHandle | null>(null);
  const trialAudioRef = useRef<HTMLAudioElement | null>(null);
  const { busy, error, run } = useAction();
  const { runPaid, costDialog } = useCostConfirm();

  const deck = lecture.deck;
  const { voice, speech_rate } = options;
  const latestVideoId = lecture.latest_video?.job_id;

  const sceneAudio = useSceneAudio({
    token,
    lectureId: lecture.id,
    contentVersion: lecture.content_version,
    voice,
    speechRate: speech_rate,
    enabled: Boolean(deck),
  });

  // Tải danh sách cách đọc dùng chung của tài khoản để ô Cách đọc tra trước.
  useEffect(() => {
    let ignore = false;
    listPronunciations(token)
      .then((items) => {
        if (!ignore) setPronunciations(items);
      })
      .catch(() => {
        // Không chặn màn hình Video nếu chưa tải được danh sách cách đọc.
      });
    return () => {
      ignore = true;
    };
  }, [token]);

  // Đổi giọng, tốc độ, lưu slide hay lưu cách đọc đều làm đổi phí cập nhật video. Chờ một nhịp
  // vì thanh kéo tốc độ đổi liên tục.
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
  }, [
    token,
    lecture.id,
    lecture.content_version,
    latestVideoId,
    voice,
    speech_rate,
    pronunciationVersion,
  ]);

  const slides = useMemo(
    () => (deck ? applyEdits(deck.slides, draft.edits) : []),
    [deck, draft.edits]
  );
  const unsavedNarrationIds = useMemo(() => Object.keys(draft.edits), [draft.edits]);
  const resolvedSelectedId = resolveSelectedSlideId(slides, selectedSlideId);

  useEffect(() => {
    if (resolvedSelectedId !== selectedSlideId) {
      setSelectedSlideId(resolvedSelectedId);
    }
  }, [resolvedSelectedId, selectedSlideId]);

  const previewDeck = useMemo(
    () =>
      deck
        ? buildPreviewDeck(
            { ...deck, slides },
            sceneAudio.audioBySlideId,
            speech_rate,
            unsavedNarrationIds
          )
        : null,
    [deck, slides, sceneAudio.audioBySlideId, speech_rate, unsavedNarrationIds]
  );

  const slideRenderOptions = lecture.render_options?.slide ?? DEFAULT_RENDER_OPTIONS.slide;
  const previewOptions = useMemo<RenderOptions>(
    () => ({
      slide: slideRenderOptions,
      video: options,
    }),
    [slideRenderOptions, options]
  );

  const handleActiveSlideChange = useCallback((slideId: string) => {
    const isEditing =
      typeof document !== "undefined" &&
      Boolean(document.activeElement?.closest("[data-scene-editing]"));
    if (shouldSyncSelectionFromPlayback(isEditing)) {
      setSelectedSlideId(slideId);
    }
  }, []);

  const handleBeforePreviewPlay = useCallback(() => {
    trialAudioRef.current?.pause();
    sceneAudio.refreshIfStale();
  }, [sceneAudio.refreshIfStale]);

  if (!deck || !previewDeck) {
    return <p className="text-sm text-fg-muted">Bài này chưa có slide.</p>;
  }

  const selectedSlide =
    slides.find((slide) => slide.slide_id === resolvedSelectedId) ?? slides[0] ?? null;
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
    unsavedNarrationIds
  );
  const isCurrent = videoIsCurrent({
    hasVideo: Boolean(lecture.latest_video),
    outdated: lecture.video_outdated,
    hasUnsavedNarration: dirty,
    options,
    builtOptions: lecture.render_options?.video ?? DEFAULT_RENDER_OPTIONS.video,
  });
  const aiBusy = lecture.active_run !== null;
  const isWritingNarration = writingNarration(lecture);
  const allHidden = allSlidesHidden(slides);

  const selectedHasUnsaved = Boolean(
    selectedSlide && Object.prototype.hasOwnProperty.call(draft.edits, selectedSlide.slide_id)
  );
  const selectedAudio = selectedSlide ? sceneAudio.audioBySlideId[selectedSlide.slide_id] : null;
  const selectedHasAudio = !selectedHasUnsaved && Boolean(selectedAudio?.audio_url);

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

  const saveSlideSetting = async (
    slideId: string,
    patch: Partial<Pick<SlideSpec, "pause_after_sec" | "hidden_from_video">>
  ) => {
    let savedOk = false;
    await run(async () => {
      const sent = draft.edits;
      const patchedSlides = deck.slides.map((slide) =>
        slide.slide_id === slideId ? { ...slide, ...patch } : slide
      );
      const nextSlides = applyEdits(patchedSlides, sent);
      const payload = toSaveDeckPayload(
        { ...deck, slides: nextSlides },
        lecture.content_version
      );
      try {
        const result = await saveDeck(token, lecture.id, payload);
        state.setLecture(result);
        draft.saved(sent, result);
        savedOk = true;
      } catch (err) {
        if (isVersionConflict(err)) {
          await state.reload();
        }
        throw err;
      }
    });
    if (!savedOk) {
      throw new Error("save_slide_setting_failed");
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

  const runPreview = async (slideId: string, trial?: NarrationPreviewTrial) => {
    await saveFirst();
    try {
      await runPaid({
        title: trial ? `Nghe thử từ "${trial.term}"` : "Nghe thử lời đọc",
        shownCost: state.estimate?.preview_cost,
        quote: async () => (await getEstimate(token, lecture.id)).preview_cost,
        start: async (expected_cost) => {
          const result = await previewNarration(token, lecture.id, {
            slide_id: slideId,
            voice: options.voice,
            speech_rate: options.speech_rate,
            expected_cost,
            ...(trial ? { trial } : {}),
          });
          const slideNumber =
            slides.find((item) => item.slide_id === slideId)?.slide_number ?? 1;
          previewHandleRef.current?.pause();
          setTrialAudio({
            slideId,
            slideNumber,
            url: result.audio_url,
            trialTerm: trial?.term,
          });
          setAudioExpired(false);
          if (!trial) {
            sceneAudio.refresh();
          }
        },
      });
    } finally {
      // Mỗi lượt nghe làm đổi số lượt miễn phí và số dư; lỗi (402...) thì số đang hiện cũng cũ.
      state.refreshEstimate();
      refreshUser();
    }
  };

  const preview = (slideId: string) => run(() => runPreview(slideId));

  const previewTrial = async (slideId: string, trial: NarrationPreviewTrial) => {
    let failed = false;
    let trialError: unknown;
    await run(async () => {
      try {
        await runPreview(slideId, trial);
      } catch (err) {
        // Giữ lỗi để hiện ngay trong ô Cách đọc, tránh hiện trùng ở đầu trang.
        failed = true;
        trialError = err;
      }
    });
    if (failed) {
      throw trialError;
    }
  };

  const savePronunciation = async (input: {
    existingId: string | null;
    term: string;
    reading: string;
  }) => {
    const savedEntry = input.existingId
      ? await updatePronunciation(token, input.existingId, {
          term: input.term,
          reading: input.reading,
        })
      : await createPronunciation(token, {
          term: input.term,
          reading: input.reading,
        });
    setPronunciations((prev) => {
      const exists = prev.some((item) => item.id === savedEntry.id);
      return exists
        ? prev.map((item) => (item.id === savedEntry.id ? savedEntry : item))
        : [savedEntry, ...prev];
    });
    setPronunciationVersion((version) => version + 1);
    sceneAudio.refresh();
    // Cách đọc đã lưu thành công; lỗi tải lại bài giảng không làm báo lỗi giả trong ô Cách đọc.
    try {
      await state.reload();
    } catch {
      // Bỏ qua lỗi tải lại nền.
    }
  };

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

  const handleSelectScene = (slideId: string) => {
    setSelectedSlideId(slideId);
    const slide = slides.find((item) => item.slide_id === slideId);
    if (canSeekPreviewToSlide(slide)) {
      previewHandleRef.current?.seekToScene(slideId);
    }
  };

  const previewsLeft =
    state.estimate?.daily_free_remaining.narration_previews ?? lecture.narration_previews_left;
  const narrationRunsLeft = state.estimate?.daily_free_remaining.narration_runs;
  const narrationCost = state.estimate?.narration_cost ?? 0;
  const previewCost = state.estimate?.preview_cost ?? 0;
  const showCitations = slideRenderOptions.show_citations;
  const hasVideo = Boolean(lecture.latest_video?.video_url);
  const canBuild =
    !allHidden && unready.length === 0 && !aiBusy && !busy && !conflicted && !isCurrent;

  return (
    <>
      <EditorColumns
        fit
        list={
          <SceneList
            slides={slides}
            deck={deck}
            selectedSlideId={resolvedSelectedId}
            audioBySlideId={sceneAudio.audioBySlideId}
            staleSlideIds={lecture.stale_narration_slide_ids}
            unsavedNarrationIds={unsavedNarrationIds}
            speechRate={speech_rate}
            showCitations={showCitations}
            renderImage={renderImage}
            renderFormulaHtml={renderFormulaHtml}
            onSelect={handleSelectScene}
          />
        }
        settings={
          <InspectorDrawer
            open={drawerOpen}
            title="Chỉnh cảnh & video"
            triggerRef={drawerTriggerRef}
            onClose={() => setDrawerOpen(false)}
          >
            <div className="min-w-0 space-y-4">
              {hasVideo && (
                <VideoPanel
                  videoId={latestVideoId ?? null}
                  videoUrl={lecture.latest_video?.video_url ?? null}
                  getFreshVideoUrl={getFreshVideoUrl}
                  videoOutdated={lecture.video_outdated}
                  videoCurrent={isCurrent}
                  shareToken={lecture.share_token}
                  onShareChange={changeShare}
                  onDownload={download}
                />
              )}
              {selectedSlide && (
                <SceneSettings
                  slide={selectedSlide}
                  disabled={busy || conflicted || isWritingNarration}
                  onPauseChange={(slideId, pause_after_sec) =>
                    saveSlideSetting(slideId, { pause_after_sec })
                  }
                  onVisibilityChange={(slideId, hidden_from_video) =>
                    saveSlideSetting(slideId, { hidden_from_video })
                  }
                  onEditSlide={(slideId) => onEditSlide?.(slideId)}
                />
              )}
              <div className="space-y-3">
                <h3 className="text-sm font-semibold text-fg">Tùy chọn cả video</h3>
                <VideoOptions options={options} onChange={setOptions} />
              </div>
            </div>
          </InspectorDrawer>
        }
      >
        {error && <Alert variant="danger">{error}</Alert>}
        {sceneAudio.error && <Alert variant="warning">{sceneAudio.error}</Alert>}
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

        <div className="flex flex-wrap items-center gap-2">
          <Button
            ref={drawerTriggerRef}
            type="button"
            size="sm"
            variant="secondary"
            className="lg:hidden"
            onClick={() => setDrawerOpen(true)}
          >
            Chỉnh cảnh & video
          </Button>
          {hasVideo && (
            <Button
              type="button"
              size="sm"
              variant="secondary"
              className="lg:hidden"
              onClick={() => setDrawerOpen(true)}
            >
              Xem video đã làm
            </Button>
          )}
          {aiWillWrite.length > 0 && (
            <Button
              type="button"
              size="sm"
              className="max-sm:order-last"
              disabled={aiBusy || busy || conflicted}
              onClick={() => writeScripts({}, state.estimate?.narration_cost)}
            >
              Viết lời đọc cho {aiWillWrite.length} slide
              {narrationCost > 0 && ` (${narrationCost} credit)`}
            </Button>
          )}
          <div className="ml-auto">
            <BuildVideoButton
              hasVideo={hasVideo}
              cost={videoCost}
              disabled={!canBuild}
              // Còn slide cần viết lời đọc thì đó mới là việc chính tiếp theo.
              primary={aiWillWrite.length === 0}
              onClick={build}
            />
          </div>
        </div>
        <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-fg-muted empty:hidden">
          {aiWillWrite.length === 0 && unready.length === 0 && !allHidden && (
            <p>Mọi slide đã có lời đọc.</p>
          )}
          {aiWillWrite.length > 0 && narrationRunsLeft !== undefined && (
            <p className={narrationCost > 0 ? undefined : "hidden sm:block"}>
              Còn {narrationRunsLeft} lượt viết lời đọc miễn phí hôm nay
              {narrationCost > 0 && `; lượt viết tiếp theo thu ${narrationCost} credit`}.
            </p>
          )}
          {allHidden && <p>Tất cả slide đang bị ẩn khỏi video nên chưa làm video được.</p>}
          {unready.length > 0 && (
            <p>
              Còn {unready.length} slide thiếu lời đọc hoặc lời đọc đã cũ nên chưa làm video được.
            </p>
          )}
          {selectedSlide?.hidden_from_video && (
            <p>
              Cảnh {selectedSlide.slide_number} đang bị ẩn khỏi video nên không hiện trong khung
              xem trước.
            </p>
          )}
          {selectedSlide && !selectedSlide.hidden_from_video && !selectedHasAudio && (
            <p className="hidden sm:block">Chưa có giọng đọc</p>
          )}
        </div>

        {allHidden ? (
          <Alert variant="warning" title="Tất cả slide đang bị ẩn khỏi video">
            Bạn hãy bật lại &quot;Hiện trong video&quot; cho ít nhất một cảnh để xem trước và
            tạo video.
          </Alert>
        ) : (
          <ScenePreview
            deck={previewDeck}
            options={previewOptions}
            handle={previewHandleRef}
            onActiveSlideChange={handleActiveSlideChange}
            onBeforePlay={handleBeforePreviewPlay}
            renderPoster={(slideId) => {
              const slide = slides.find((item) => item.slide_id === slideId);
              return slide ? (
                <ResponsiveSlideViewport
                  slide={slide}
                  deck={deck}
                  totalSlides={slides.length}
                  showCitations={showCitations}
                  renderImage={renderImage}
                  renderFormulaHtml={renderFormulaHtml}
                />
              ) : null;
            }}
          />
        )}

        {selectedSlide && (
          <fieldset disabled={isWritingNarration} className="min-w-0">
            <SceneNarration
              slide={selectedSlide}
              allSlides={slides}
              outdatedSlideIds={lecture.stale_narration_slide_ids}
              waitingSlideIds={waiting}
              symbolSlideIds={lecture.symbol_narration_slide_ids}
              previewsLeft={previewsLeft}
              previewCost={previewCost}
              dirty={dirty}
              saving={busy}
              saveDisabled={conflicted || busy}
              rewriteDisabled={aiBusy || busy || conflicted}
              previewDisabled={busy || conflicted}
              confirmDisabled={busy || conflicted}
              onChange={draft.change}
              onPreview={preview}
              onRewrite={(slideId) => writeScripts({ overwrite_slide_ids: [slideId] })}
              onConfirm={confirmNarration}
              onSave={() => void run(saveFirst)}
              pronunciations={pronunciations}
              onPreviewTrial={previewTrial}
              onSavePronunciation={savePronunciation}
            />
          </fieldset>
        )}

        {trialAudio && (
          <div className="flex flex-col gap-2 rounded-xl border border-border bg-surface-elevated px-3 py-2 sm:flex-row sm:items-center">
            <p className="text-xs font-medium text-fg-secondary">
              {trialAudio.trialTerm
                ? `Đang nghe thử từ "${trialAudio.trialTerm}" (cảnh ${trialAudio.slideNumber})`
                : `Đang nghe thử cảnh ${trialAudio.slideNumber}`}
            </p>
            <audio
              ref={trialAudioRef}
              src={trialAudio.url}
              controls
              autoPlay
              onPlay={() => previewHandleRef.current?.pause()}
              onError={() => {
                setTrialAudio(null);
                setAudioExpired(true);
              }}
              className="h-9 w-full min-w-0 sm:flex-1"
            />
          </div>
        )}
        {audioExpired && (
          <Alert variant="warning">
            Đoạn nghe thử đã hết hạn. Bạn bấm Nghe cảnh này để nghe lại; lời đọc chưa đổi thì
            không mất phí.
          </Alert>
        )}
      </EditorColumns>
      {costDialog}
    </>
  );
}
