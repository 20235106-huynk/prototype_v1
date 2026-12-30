"use client";

/**
 * Bản nháp bộ slide giữ ở LectureWorkspace để chuyển bước không mất chữ.
 * Tự lưu sau 1,5 giây ngừng gõ, xử lý 409 bằng ghép từng ô và cảnh báo khi đóng trang.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import {
  blockModule,
  isBuiltinElementType,
  packAccepts,
  SLIDE_ELEMENT_META,
  type BlockProblem,
  type Lecture,
  type PackElement,
  type SlideDeckSpec,
  type SlideElementType,
} from "@lecture/design-system";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { isSlideLocked, writingWholeLecture } from "@/features/lecture-workspace/writing";
import { ApiError, errorMessage, getLecture, saveDeck } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  afterSave,
  discardConflicted,
  isDirty,
  keepMine,
  receive,
  savedSlideIds,
  startDraft,
  type DeckConflicts,
  type DeckDraft,
} from "./deck-draft";
import {
  EMPTY_HISTORY,
  rebaseHistory,
  recordChange,
  redo as redoHistory,
  remapSlideIds,
  undo as undoHistory,
  type DeckHistory,
} from "./deck-history";
import { deckProblem } from "./element-form";
import { toSaveDeckPayload } from "./save-payload";

const AUTOSAVE_DELAY_MS = 1500;
const NONE: DeckConflicts = { slideIds: [], deck: false };
const CONFLICT_ERROR =
  "Slide đã được đổi ở nơi khác. Hãy chọn giữ bản đang sửa hoặc bỏ để xem bản mới.";
const LOCKED_ERROR = "Hệ thống đang soạn cả bài, chưa lưu được lúc này.";
const SLIDE_LOCKED_NOTICE = "Slide này đang được AI xử lý, chưa hoàn tác được.";

export interface FlushResult {
  ok: boolean;
  error?: string;
}

function hasAnyConflict(conflicts: DeckConflicts): boolean {
  return conflicts.deck || conflicts.slideIds.length > 0;
}

function applyIdMap(deck: SlideDeckSpec, ids: ReadonlyMap<string, string>): SlideDeckSpec {
  if (ids.size === 0) return deck;
  return {
    ...deck,
    slides: deck.slides.map((slide) => {
      const mapped = ids.get(slide.slide_id);
      return mapped ? { ...slide, slide_id: mapped } : slide;
    }),
  };
}

export function useDeckDraft(state: LectureState, onSlidesStep: boolean) {
  const { token } = useAuth();
  const { lecture, setLecture } = state;

  const [stored, setStored] = useState<{ lectureId: string; draft: DeckDraft } | null>(null);
  const [historyStored, setHistoryStored] = useState<{
    lectureId: string;
    history: DeckHistory;
  } | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const activeDraft =
    lecture?.deck && stored && stored.lectureId === lecture.id ? stored.draft : null;
  const activeHistory =
    lecture?.deck && historyStored && historyStored.lectureId === lecture.id
      ? historyStored.history
      : EMPTY_HISTORY;

  // Ref để các hàm bất đồng bộ luôn đọc được bản mới nhất mà không bị stale closure.
  const draftRef = useRef<DeckDraft | null>(activeDraft);
  draftRef.current = activeDraft;

  const historyRef = useRef<DeckHistory>(activeHistory);
  historyRef.current = activeHistory;

  const lectureRef = useRef(lecture);
  lectureRef.current = lecture;

  const tokenRef = useRef(token);
  tokenRef.current = token;

  const inFlightRef = useRef<Promise<FlushResult> | null>(null);
  const historyQueueRef = useRef<Promise<unknown>>(Promise.resolve());
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastServerDeckRef = useRef<string | null>(null);
  const draftLectureIdRef = useRef<string | null>(null);

  const commitDraft = useCallback((id: string, next: DeckDraft | null) => {
    draftRef.current = next;
    setStored(next ? { lectureId: id, draft: next } : null);
  }, []);

  const commitHistory = useCallback((id: string, next: DeckHistory) => {
    historyRef.current = next;
    setHistoryStored({ lectureId: id, history: next });
  }, []);

  const syncHistory = useCallback(
    (
      id: string,
      beforeLocal: SlideDeckSpec,
      afterLocal: SlideDeckSpec,
      ids: ReadonlyMap<string, string>
    ) => {
      const remapped = remapSlideIds(historyRef.current, ids);
      const rebased = rebaseHistory(remapped, applyIdMap(beforeLocal, ids), afterLocal);
      commitHistory(id, rebased);
    },
    [commitHistory]
  );

  // Khởi tạo hoặc ghép bản mới từ máy chủ khi lecture.deck thay đổi.
  const lectureId = lecture?.id ?? "";
  const serverDeckJson = lecture?.deck ? JSON.stringify(lecture.deck) : null;

  useEffect(() => {
    if (!lectureId || !serverDeckJson) {
      lastServerDeckRef.current = null;
      draftLectureIdRef.current = null;
      historyRef.current = EMPTY_HISTORY;
      setHistoryStored(null);
      setNotice(null);
      return;
    }
    if (
      lastServerDeckRef.current === serverDeckJson &&
      draftRef.current &&
      draftLectureIdRef.current === lectureId
    ) {
      return;
    }
    lastServerDeckRef.current = serverDeckJson;
    const serverDeck = JSON.parse(serverDeckJson) as SlideDeckSpec;
    if (!draftRef.current || draftLectureIdRef.current !== lectureId) {
      draftLectureIdRef.current = lectureId;
      commitDraft(lectureId, startDraft(serverDeck));
      commitHistory(lectureId, EMPTY_HISTORY);
      setNotice(null);
      return;
    }
    const beforeLocal = draftRef.current.local;
    const next = receive(draftRef.current, serverDeck);
    commitDraft(lectureId, next);
    syncHistory(lectureId, beforeLocal, next.local, savedSlideIds(beforeLocal, next.local));
  }, [lectureId, serverDeckJson, commitDraft, commitHistory, syncHistory]);

  // Lần chạy AI kết thúc thì cho phép tự lưu thử lại nếu trước đó bị lỗi.
  const activeRunId = lecture?.active_run?.id ?? null;
  const prevRunIdRef = useRef<string | null>(activeRunId);
  useEffect(() => {
    if (prevRunIdRef.current && !activeRunId) {
      setError(null);
    }
    prevRunIdRef.current = activeRunId;
  }, [activeRunId]);

  const performSave = useCallback(async (): Promise<FlushResult> => {
    const currentLecture = lectureRef.current;
    const currentDraft = draftRef.current;
    if (!currentLecture || !currentDraft) return { ok: true };
    if (hasAnyConflict(currentDraft.conflicts)) return { ok: false, error: CONFLICT_ERROR };
    if (!isDirty(currentDraft)) return { ok: true };
    if (writingWholeLecture(currentLecture)) return { ok: false, error: LOCKED_ERROR };

    setSaving(true);
    setError(null);
    try {
      let workingLecture = currentLecture;
      let workingDraft = currentDraft;

      for (let attempt = 0; attempt < 2; attempt += 1) {
        const sent = workingDraft.local;
        const labelOf = (type: SlideElementType) =>
          isBuiltinElementType(type)
            ? SLIDE_ELEMENT_META[type].label
            : (blockModule(type)?.label ?? type);
        const packProblems = (el: PackElement): readonly BlockProblem[] => {
          const mod = blockModule(el.type);
          if (!mod?.problems || !packAccepts(mod, el)) return [];
          try {
            return mod.problems(el).filter((item) => item.blocking !== false);
          } catch {
            return [];
          }
        };
        const problem = deckProblem(sent, labelOf, packProblems);
        if (problem) {
          setError(problem);
          return { ok: false, error: problem };
        }
        const payload = toSaveDeckPayload(sent, workingLecture.content_version);
        try {
          const saved = await saveDeck(tokenRef.current, workingLecture.id, payload);
          if (saved.deck && draftRef.current) {
            const updated = afterSave(draftRef.current, sent, saved.deck);
            lastServerDeckRef.current = JSON.stringify(saved.deck);
            commitDraft(saved.id, updated);
            // Máy chủ chỉ chuẩn hóa lại bản vừa gửi, nên các bước cũ giữ nguyên, chỉ đổi mã slide.
            commitHistory(
              saved.id,
              remapSlideIds(historyRef.current, savedSlideIds(sent, saved.deck))
            );
          }
          lectureRef.current = saved;
          setLecture(saved);
          return { ok: true };
        } catch (err) {
          if (err instanceof ApiError && err.conflict?.code === "version_conflict") {
            const fresh = await getLecture(tokenRef.current, workingLecture.id);
            lectureRef.current = fresh;
            setLecture(fresh);
            if (!fresh.deck || !draftRef.current) {
              return { ok: false, error: "Không tải được bản slide mới nhất." };
            }
            const beforeLocal = draftRef.current.local;
            const merged = receive(draftRef.current, fresh.deck);
            lastServerDeckRef.current = JSON.stringify(fresh.deck);
            commitDraft(fresh.id, merged);
            syncHistory(
              fresh.id,
              beforeLocal,
              merged.local,
              savedSlideIds(beforeLocal, merged.local)
            );
            if (hasAnyConflict(merged.conflicts)) return { ok: false, error: CONFLICT_ERROR };
            if (!isDirty(merged)) return { ok: true };
            workingLecture = fresh;
            workingDraft = merged;
            continue;
          }
          const msg = errorMessage(err);
          setError(msg);
          return { ok: false, error: msg };
        }
      }

      const msg = "Bài giảng vừa được cập nhật ở nơi khác. Bạn thử lưu lại.";
      setError(msg);
      return { ok: false, error: msg };
    } catch (err) {
      const msg = errorMessage(err);
      setError(msg);
      return { ok: false, error: msg };
    } finally {
      setSaving(false);
    }
  }, [setLecture, commitDraft, commitHistory, syncHistory]);

  const runSingleFlight = useCallback(async (): Promise<FlushResult> => {
    // Vòng lặp: nhiều nơi cùng chờ thì chỉ một nơi được lưu tiếp.
    while (inFlightRef.current) {
      await inFlightRef.current;
    }
    const current = draftRef.current;
    const currentLecture = lectureRef.current;
    if (!current || !currentLecture) return { ok: true };
    if (hasAnyConflict(current.conflicts)) return { ok: false, error: CONFLICT_ERROR };
    if (!isDirty(current)) return { ok: true };
    if (writingWholeLecture(currentLecture)) return { ok: false, error: LOCKED_ERROR };

    const task = performSave().finally(() => {
      if (inFlightRef.current === task) {
        inFlightRef.current = null;
      }
    });
    inFlightRef.current = task;
    const result = await task;
    // Nếu trong lúc lưu giáo viên gõ thêm và không có lỗi/xung đột thì lưu tiếp cho xong.
    if (
      result.ok &&
      draftRef.current &&
      isDirty(draftRef.current) &&
      !hasAnyConflict(draftRef.current.conflicts)
    ) {
      return runSingleFlight();
    }
    return result;
  }, [performSave]);

  const flush = useCallback(async (): Promise<FlushResult> => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    setError(null);
    return runSingleFlight();
  }, [runSingleFlight]);

  const dirty = activeDraft ? isDirty(activeDraft) : false;
  const conflicts = activeDraft?.conflicts ?? NONE;
  const hasConflict = hasAnyConflict(conflicts);
  const locked = lecture ? writingWholeLecture(lecture) : false;

  // Tự lưu 1,5 giây sau lần sửa cuối khi ở bước Slide, không xung đột, không lỗi, AI không khóa.
  useEffect(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    if (!onSlidesStep || !dirty || hasConflict || locked || error !== null) {
      return;
    }
    timerRef.current = setTimeout(() => {
      timerRef.current = null;
      void runSingleFlight();
    }, AUTOSAVE_DELAY_MS);

    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
    };
  }, [onSlidesStep, dirty, hasConflict, locked, error, activeDraft?.local, runSingleFlight]);

  // Rời trang bằng liên kết trong web thì lưu ngay phần đang sửa dở.
  useEffect(() => {
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      const sendLatest = () => {
        const currentDraft = draftRef.current;
        const currentLecture = lectureRef.current;
        if (
          !currentDraft ||
          !currentLecture ||
          !isDirty(currentDraft) ||
          hasAnyConflict(currentDraft.conflicts) ||
          writingWholeLecture(currentLecture)
        ) {
          return;
        }
        void saveDeck(
          tokenRef.current,
          currentLecture.id,
          toSaveDeckPayload(currentDraft.local, currentLecture.content_version)
        ).catch(() => undefined);
      };
      if (inFlightRef.current) {
        void inFlightRef.current.then(sendLatest);
      } else {
        sendLatest();
      }
    };
  }, []);

  // Cảnh báo nếu rời trang khi còn chữ chưa lưu.
  useEffect(() => {
    if (!dirty) return;
    const warnBeforeLeaving = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener("beforeunload", warnBeforeLeaving);
    return () => window.removeEventListener("beforeunload", warnBeforeLeaving);
  }, [dirty]);

  const change = useCallback(
    (nextDeck: SlideDeckSpec) => {
      const currentLecture = lectureRef.current;
      const currentDraft = draftRef.current;
      if (!currentLecture || !currentDraft) return;
      const beforeLocal = currentDraft.local;
      setError(null);
      setNotice(null);
      commitDraft(currentLecture.id, { ...currentDraft, local: nextDeck });
      commitHistory(
        currentLecture.id,
        recordChange(historyRef.current, beforeLocal, nextDeck, Date.now())
      );
    },
    [commitDraft, commitHistory]
  );

  const runHistoryStep = useCallback(
    (direction: "undo" | "redo"): Promise<string | null> => {
      const expectedLectureId = lectureRef.current?.id;
      const task = historyQueueRef.current.then(async (): Promise<string | null> => {
        // Chờ lần lưu đang chạy xong để mã slide và mốc máy chủ khớp nhau.
        while (inFlightRef.current) {
          await inFlightRef.current;
        }
        const currentLecture = lectureRef.current;
        const currentDraft = draftRef.current;
        if (!currentLecture || currentLecture.id !== expectedLectureId || !currentDraft) {
          return null;
        }
        if (hasAnyConflict(currentDraft.conflicts) || writingWholeLecture(currentLecture)) {
          return null;
        }

        const options = {
          savedIds: new Set(currentDraft.base.slides.map((s) => s.slide_id)),
          isLocked: (slideId: string) => isSlideLocked(currentLecture, slideId),
        };
        const result =
          direction === "undo"
            ? undoHistory(historyRef.current, currentDraft.local, options)
            : redoHistory(historyRef.current, currentDraft.local, options);

        if (result.status === "empty") {
          // Các bước còn lại không khác gì bản đang mở, bỏ đi để nút không sáng mà bấm không được.
          const side = direction === "undo" ? { past: [] } : { future: [] };
          commitHistory(currentLecture.id, { ...historyRef.current, ...side });
          return null;
        }
        if (result.status === "locked") {
          setNotice(SLIDE_LOCKED_NOTICE);
          return null;
        }

        setError(null);
        setNotice(null);
        commitHistory(currentLecture.id, result.history);
        commitDraft(currentLecture.id, { ...currentDraft, local: result.deck });
        return result.slideId;
      });
      historyQueueRef.current = task.catch(() => null);
      return task;
    },
    [commitDraft, commitHistory]
  );

  const undo = useCallback(() => runHistoryStep("undo"), [runHistoryStep]);
  const redo = useCallback(() => runHistoryStep("redo"), [runHistoryStep]);

  const acceptMine = useCallback(() => {
    const currentLecture = lectureRef.current;
    const currentDraft = draftRef.current;
    if (!currentLecture || !currentDraft) return;
    setError(null);
    setNotice(null);
    commitDraft(currentLecture.id, keepMine(currentDraft));
  }, [commitDraft]);

  const acceptServerForConflicted = useCallback(() => {
    const currentLecture = lectureRef.current;
    const currentDraft = draftRef.current;
    if (!currentLecture || !currentDraft) return;
    const beforeLocal = currentDraft.local;
    const next = discardConflicted(currentDraft);
    setError(null);
    setNotice(null);
    commitDraft(currentLecture.id, next);
    syncHistory(currentLecture.id, beforeLocal, next.local, new Map());
  }, [commitDraft, syncHistory]);

  const resetToServer = useCallback(() => {
    const currentLecture = lectureRef.current;
    if (!currentLecture?.deck) return;
    setError(null);
    setNotice(null);
    lastServerDeckRef.current = JSON.stringify(currentLecture.deck);
    commitDraft(currentLecture.id, startDraft(currentLecture.deck));
    commitHistory(currentLecture.id, EMPTY_HISTORY);
  }, [commitDraft, commitHistory]);

  const canUndo = !hasConflict && !locked && activeHistory.past.length > 0;
  const canRedo = !hasConflict && !locked && activeHistory.future.length > 0;

  return {
    deck: activeDraft?.local ?? lecture?.deck ?? null,
    dirty,
    saving,
    error,
    notice,
    conflicts,
    hasConflict,
    canUndo,
    canRedo,
    change,
    undo,
    redo,
    flush,
    getContentVersion: () => lectureRef.current?.content_version ?? 0,
    keepMine: acceptMine,
    discardConflicted: acceptServerForConflicted,
    resetToServer,
  };
}

export type DeckDraftState = ReturnType<typeof useDeckDraft>;
