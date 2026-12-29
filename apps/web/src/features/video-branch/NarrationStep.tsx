"use client";

/** Màn hình Lời đọc: sửa và nghe từng câu, chỉnh cách đọc và giọng, rồi mới sang Video. */
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  DEFAULT_RENDER_OPTIONS,
  ResponsiveSlideViewport,
  type Lecture,
  type NarrationPayload,
  type NarrationPreviewTrial,
  type Pronunciation,
  type SentenceAudio,
  type VideoCustomization,
} from "@lecture/design-system";
import { useCostConfirm } from "@/features/cost-confirm/use-cost-confirm";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { writingNarration } from "@/features/lecture-workspace/writing";
import { InspectorDrawer } from "@/features/slide-studio/InspectorDrawer";
import {
  createPronunciation,
  getEstimate,
  getSceneAudio,
  listPronunciations,
  previewNarration,
  updatePronunciation,
  writeNarration,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { renderFormulaHtml } from "@/lib/formula";
import { useAction } from "@/lib/use-action";
import { useFreshImages } from "@/lib/use-fresh-images";
import { Alert, Button, EditorColumns } from "@/ui";
import { FRAME_AREA, FRAME_SIZE } from "./frame-classes";
import { applyEdits } from "./narration-draft";
import { normalizeSentence, sentenceStates } from "./narration-sentences";
import {
  allSlidesHidden,
  formatSceneDuration,
  resolveSceneDuration,
  resolveSelectedSlideId,
} from "./scene-plan";
import { saveNarration, type SaveNarrationExtra } from "./save-narration";
import { SceneList } from "./SceneList";
import { SceneNarration } from "./SceneNarration";
import { SceneSettings } from "./SceneSettings";
import { useClipPlayer } from "./use-clip-player";
import type { NarrationDraft } from "./use-narration-draft";
import { useSceneAudio } from "./use-scene-audio";
import { VoiceOptions } from "./VideoOptions";
import { pendingNarration } from "./video-plan";

const NO_SENTENCES: readonly SentenceAudio[] = [];
// Mã đoạn đang phát; câu lẻ thì dùng chính chữ của câu.
const WHOLE_SCENE = "ca-canh";
const TRIAL = "cach-doc";

export function NarrationStep({
  state,
  lecture,
  draft,
  options,
  onOptionsChange,
  initialSlideId,
  onEditSlide,
  onOpenVideo,
}: {
  state: LectureState;
  lecture: Lecture;
  draft: NarrationDraft;
  /** Giữ ở LectureWorkspace vì màn hình Video dùng chung. */
  options: VideoCustomization;
  onOptionsChange: (options: VideoCustomization) => void;
  /** Cảnh cần mở sẵn; null thì mở cảnh đầu. */
  initialSlideId: string | null;
  onEditSlide: (slideId: string) => void;
  onOpenVideo: () => void;
}) {
  const { token, refreshUser } = useAuth();
  const renderImage = useFreshImages(state.refreshImages);
  const [pronunciations, setPronunciations] = useState<Pronunciation[]>([]);
  const [audioExpired, setAudioExpired] = useState(false);
  const [selectedSlideId, setSelectedSlideId] = useState<string | null>(
    initialSlideId ?? lecture.deck?.slides[0]?.slide_id ?? null
  );
  /** Câu đang chờ máy đọc. */
  const [pendingText, setPendingText] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const drawerTriggerRef = useRef<HTMLButtonElement | null>(null);
  const { busy, error, run } = useAction();
  const { runPaid, costDialog } = useCostConfirm();

  const deck = lecture.deck;
  const { voice, speech_rate } = options;

  const sceneAudio = useSceneAudio({
    token,
    lectureId: lecture.id,
    contentVersion: lecture.content_version,
    voice,
    speechRate: speech_rate,
    enabled: Boolean(deck),
  });

  const clip = useClipPlayer(() => {
    setAudioExpired(true);
    sceneAudio.refresh();
  });
  const stopClip = clip.stop;

  // Tải danh sách cách đọc dùng chung của tài khoản để ô Cách đọc tra trước.
  useEffect(() => {
    let ignore = false;
    listPronunciations(token)
      .then((items) => {
        if (!ignore) setPronunciations(items);
      })
      .catch(() => {
        // Không chặn màn hình Lời đọc nếu chưa tải được danh sách cách đọc.
      });
    return () => {
      ignore = true;
    };
  }, [token]);

  const slides = useMemo(
    () => (deck ? applyEdits(deck.slides, draft.edits) : []),
    [deck, draft.edits]
  );
  const unsavedNarrationIds = useMemo(() => Object.keys(draft.edits), [draft.edits]);
  const resolvedSelectedId = resolveSelectedSlideId(slides, selectedSlideId);

  // Sang cảnh khác hoặc đổi giọng thì dừng câu đang phát.
  useEffect(() => stopClip, [resolvedSelectedId, voice, speech_rate, stopClip]);

  useEffect(() => {
    if (resolvedSelectedId !== selectedSlideId) {
      setSelectedSlideId(resolvedSelectedId);
    }
  }, [resolvedSelectedId, selectedSlideId]);

  // Mở từ màn hình Video thì cuộn danh sách tới đúng cảnh, chỉ lúc mới vào.
  const openedSlideIdRef = useRef(initialSlideId);
  useEffect(() => {
    const slideId = openedSlideIdRef.current;
    if (!slideId) return;
    document
      .querySelector(`[data-scene-thumbnail="${CSS.escape(slideId)}"]`)
      ?.parentElement?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, []);

  const slideRenderOptions = lecture.render_options?.slide ?? DEFAULT_RENDER_OPTIONS.slide;
  if (!deck) {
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
  const aiBusy = lecture.active_run !== null;
  const isWritingNarration = writingNarration(lecture);
  const allHidden = allSlidesHidden(slides);

  const selectedHasUnsaved = Boolean(
    selectedSlide && Object.prototype.hasOwnProperty.call(draft.edits, selectedSlide.slide_id)
  );
  const selectedAudio = selectedSlide ? sceneAudio.audioBySlideId[selectedSlide.slide_id] : null;
  const selectedHasAudio = !selectedHasUnsaved && Boolean(selectedAudio?.audio_url);

  const savedSentences = selectedAudio?.sentences ?? NO_SENTENCES;
  // Mọi câu đã có giọng thì nghe cả cảnh chỉ là nối lại, không tốn lượt.
  const allVoiced =
    selectedHasAudio ||
    (selectedSlide !== null &&
      sentenceStates(selectedSlide.narration_script, savedSentences).every(
        (sentence) => sentence.audio !== null
      ));

  const saveSlideSetting = async (scene: NonNullable<SaveNarrationExtra["scene"]>) => {
    let savedOk = false;
    await run(async () => {
      await saveNarration(token, state, lecture, draft, { scene });
      savedOk = true;
    });
    if (!savedOk) {
      throw new Error("save_slide_setting_failed");
    }
  };

  const saveFirst = async () => {
    if (!dirty) return;
    await saveNarration(token, state, lecture, draft);
  };

  const confirmNarration = (slideId: string) =>
    run(() => saveNarration(token, state, lecture, draft, { confirmedSlideId: slideId }));

  const openVideo = () =>
    run(async () => {
      await saveFirst();
      onOpenVideo();
    });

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

  const playSentence = (
    text: string,
    audio: Pick<SentenceAudio, "audio_url" | "start" | "end">
  ) => {
    if (!audio.audio_url) return;
    setAudioExpired(false);
    clip.play({
      key: normalizeSentence(text),
      url: audio.audio_url,
      start: audio.start,
      end: audio.end,
    });
  };

  /** Tạo giọng cho một câu; `reread` là đọc lại dù câu đã có giọng. */
  const readSentence = (slideId: string, text: string, reread: boolean) =>
    run(async () => {
      stopClip();
      setPendingText(text);
      try {
        await saveFirst();
        const script = slides.find((slide) => slide.slide_id === slideId)?.narration_script ?? "";
        const voicePayload = { slide_id: slideId, voice, speech_rate };
        const agreed = await runPaid({
          title: reread ? "Đọc lại một câu" : "Tạo giọng cho một câu",
          shownCost: state.estimate?.preview_cost,
          quote: async () => (await getEstimate(token, lecture.id)).preview_cost,
          start: async (expected_cost) => {
            const result = await previewNarration(token, lecture.id, {
              ...voicePayload,
              expected_cost,
              sentence: text,
              reread,
            });
            playSentence(text, { audio_url: result.audio_url, start: null, end: null });
          },
        });
        if (!agreed) return;
        // Đủ giọng mọi câu thì nối luôn cả cảnh (không tốn lượt) để cảnh đủ giọng.
        const others = sentenceStates(script, savedSentences).filter((item) => item.text !== text);
        if (others.every((item) => item.audio !== null)) {
          await previewNarration(token, lecture.id, { ...voicePayload, expected_cost: 0 }).catch(
            () => undefined // Bấm Nghe cả cảnh sẽ nối lại và báo lỗi nếu có.
          );
        }
        // Đọc lại làm video đã dựng thành bản cũ.
        if (reread) await state.reload();
      } finally {
        setPendingText(null);
        sceneAudio.refresh();
        state.refreshEstimate();
        refreshUser();
      }
    });

  const runPreview = async (slideId: string, trial?: NarrationPreviewTrial) => {
    stopClip();
    await saveFirst();
    try {
      await runPaid({
        title: trial ? `Nghe thử từ "${trial.term}"` : "Nghe thử lời đọc",
        shownCost: !trial && allVoiced ? 0 : state.estimate?.preview_cost,
        quote: async () => (await getEstimate(token, lecture.id)).preview_cost,
        start: async (expected_cost) => {
          const result = await previewNarration(token, lecture.id, {
            slide_id: slideId,
            voice: options.voice,
            speech_rate: options.speech_rate,
            expected_cost,
            ...(trial ? { trial } : {}),
          });
          setAudioExpired(false);
          if (trial) {
            clip.play({ key: TRIAL, url: result.audio_url });
            return;
          }
          // Lấy mốc từng câu để tô câu đang đọc; không lấy được thì vẫn phát.
          const cues = await getSceneAudio(token, lecture.id, { voice, speech_rate })
            .then(({ scenes }) => scenes.find((item) => item.slide_id === slideId)?.captions)
            .catch(() => null);
          clip.play({ key: WHOLE_SCENE, url: result.audio_url, cues });
          sceneAudio.refresh();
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
    sceneAudio.refresh();
    // Cách đọc đã lưu thành công; lỗi tải lại bài giảng không làm báo lỗi giả trong ô Cách đọc.
    try {
      await state.reload();
    } catch {
      // Bỏ qua lỗi tải lại nền.
    }
  };

  const handleSelectScene = (slideId: string) => {
    setSelectedSlideId(slideId);
  };

  const previewsLeft =
    state.estimate?.daily_free_remaining.narration_previews ?? lecture.narration_previews_left;
  const narrationRunsLeft = state.estimate?.daily_free_remaining.narration_runs;
  const narrationCost = state.estimate?.narration_cost ?? 0;
  const previewCost = state.estimate?.preview_cost ?? 0;
  const showCitations = slideRenderOptions.show_citations;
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
            title="Chỉnh cảnh & giọng"
            triggerRef={drawerTriggerRef}
            onClose={() => setDrawerOpen(false)}
          >
            <div className="min-w-0 space-y-4">
              {selectedSlide && (
                <SceneSettings
                  slide={selectedSlide}
                  disabled={busy || conflicted || isWritingNarration}
                  onPauseChange={(slideId, pause_after_sec) =>
                    saveSlideSetting({ slideId, patch: { pause_after_sec } })
                  }
                  onVisibilityChange={(slideId, hidden_from_video) =>
                    saveSlideSetting({ slideId, patch: { hidden_from_video } })
                  }
                  onEditSlide={onEditSlide}
                />
              )}
              <div className="space-y-3">
                <h3 className="text-sm font-semibold text-fg">Giọng đọc cả bài</h3>
                <VoiceOptions options={options} onChange={onOptionsChange} />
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
            Chỉnh cảnh & giọng
          </Button>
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
            <Button
              type="button"
              size="sm"
              // Còn slide cần viết lời đọc thì đó mới là việc chính tiếp theo.
              variant={aiWillWrite.length === 0 ? "primary" : "secondary"}
              disabled={busy || conflicted}
              onClick={openVideo}
            >
              Tiếp tục đến Video
            </Button>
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
          {!allHidden && selectedSlide?.hidden_from_video && (
            <p>
              Cảnh {selectedSlide.slide_number} đang bị ẩn khỏi video.
            </p>
          )}
        </div>

        {selectedSlide && (
          <div data-scene-preview="true" className={FRAME_AREA}>
            <div className={`overflow-hidden rounded-xl border border-border bg-surface-muted ${FRAME_SIZE}`}>
              <ResponsiveSlideViewport
                slide={selectedSlide}
                deck={deck}
                totalSlides={slides.length}
                showCitations={showCitations}
                renderImage={renderImage}
                renderFormulaHtml={renderFormulaHtml}
              />
            </div>
          </div>
        )}

        {selectedSlide && (
          <fieldset disabled={isWritingNarration} className="min-w-0">
            <SceneNarration
              slide={selectedSlide}
              allSlides={slides}
              outdatedSlideIds={lecture.stale_narration_slide_ids}
              waitingSlideIds={waiting}
              symbolSlideIds={lecture.symbol_narration_slide_ids}
              durationText={formatSceneDuration(
                resolveSceneDuration(selectedSlide, selectedAudio, speech_rate, selectedHasUnsaved)
              )}
              savedSentences={savedSentences}
              playingText={clip.playing ? (clip.playing.text ?? clip.playing.key) : null}
              scenePlaying={clip.playing?.key === WHOLE_SCENE}
              trialPlaying={clip.playing?.key === TRIAL}
              pendingText={pendingText}
              previewsLeft={previewsLeft}
              previewCost={previewCost}
              scenePreviewCost={allVoiced ? 0 : previewCost}
              dirty={dirty}
              saving={busy}
              saveDisabled={conflicted || busy}
              rewriteDisabled={aiBusy || busy || conflicted}
              previewDisabled={busy || conflicted}
              confirmDisabled={busy || conflicted}
              onChange={draft.change}
              onPreview={preview}
              onPlaySentence={(sentence) => playSentence(sentence.text, sentence)}
              onStop={stopClip}
              onReadSentence={readSentence}
              onRewrite={(slideId) => writeScripts({ overwrite_slide_ids: [slideId] })}
              onConfirm={confirmNarration}
              onSave={() => void run(saveFirst)}
              pronunciations={pronunciations}
              onPreviewTrial={previewTrial}
              onSavePronunciation={savePronunciation}
            />
          </fieldset>
        )}

        {audioExpired && (
          <Alert variant="warning">
            Đoạn nghe thử đã hết hạn. Bạn bấm nghe lại; lời đọc chưa đổi thì không mất phí.
          </Alert>
        )}
      </EditorColumns>
      {costDialog}
    </>
  );
}
