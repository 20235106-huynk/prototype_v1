"use client";

/**
 * Bản nháp bộ slide giữ ở LectureWorkspace để chuyển bước không mất chữ.
 * Tự lưu sau 1,5 giây ngừng gõ, xử lý 409 bằng ghép từng ô và cảnh báo khi đóng trang.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { SLIDE_ELEMENT_META, type Lecture, type SlideDeckSpec } from "@lecture/design-system";
import type { LectureState } from "@/features/lecture-workspace/use-lecture";
import { writingWholeLecture } from "@/features/lecture-workspace/writing";
import { ApiError, errorMessage, getLecture, saveDeck } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  afterSave,
  discardConflicted,
  isDirty,
  keepMine,
  receive,
  startDraft,
  type DeckConflicts,
  type DeckDraft,
} from "./deck-draft";
import { deckProblem } from "./element-form";
import { toSaveDeckPayload } from "./save-payload";

const AUTOSAVE_DELAY_MS = 1500;
const NONE: DeckConflicts = { slideIds: [], deck: false };
const CONFLICT_ERROR =
  "Slide đã được đổi ở nơi khác. Hãy chọn giữ bản đang sửa hoặc bỏ để xem bản mới.";
const LOCKED_ERROR = "Hệ thống đang soạn cả bài, chưa lưu được lúc này.";

export interface FlushResult {
  ok: boolean;
  error?: string;
}

function hasAnyConflict(conflicts: DeckConflicts): boolean {
  return conflicts.deck || conflicts.slideIds.length > 0;
}

export function useDeckDraft(state: LectureState, onSlidesStep: boolean) {
  const { token } = useAuth();
  const { lecture, setLecture } = state;

  const [stored, setStored] = useState<{ lectureId: string; draft: DeckDraft } | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeDraft =
    lecture?.deck && stored && stored.lectureId === lecture.id ? stored.draft : null;

  // Ref để các hàm bất đồng bộ luôn đọc được bản mới nhất mà không bị stale closure.
  const draftRef = useRef<DeckDraft | null>(activeDraft);
  draftRef.current = activeDraft;

  const lectureRef = useRef(lecture);
  lectureRef.current = lecture;

  const tokenRef = useRef(token);
  tokenRef.current = token;

  const inFlightRef = useRef<Promise<FlushResult> | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastServerDeckRef = useRef<string | null>(null);

  const commitDraft = useCallback((lectureId: string, next: DeckDraft | null) => {
    draftRef.current = next;
    setStored(next ? { lectureId, draft: next } : null);
  }, []);

  // Khởi tạo hoặc ghép bản mới từ máy chủ khi lecture.deck thay đổi.
  const lectureId = lecture?.id ?? "";
  const serverDeckJson = lecture?.deck ? JSON.stringify(lecture.deck) : null;

  useEffect(() => {
    if (!lectureId || !serverDeckJson) {
      lastServerDeckRef.current = null;
      return;
    }
    if (lastServerDeckRef.current === serverDeckJson && draftRef.current) {
      return;
    }
    lastServerDeckRef.current = serverDeckJson;
    const serverDeck = JSON.parse(serverDeckJson) as SlideDeckSpec;
    setStored((prev) => {
      if (!prev || prev.lectureId !== lectureId) {
        const next = startDraft(serverDeck);
        draftRef.current = next;
        return { lectureId, draft: next };
      }
      const next = receive(prev.draft, serverDeck);
      draftRef.current = next;
      return { lectureId, draft: next };
    });
  }, [lectureId, serverDeckJson]);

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
        const problem = deckProblem(sent, (type) => SLIDE_ELEMENT_META[type].label);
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
            const merged = receive(draftRef.current, fresh.deck);
            lastServerDeckRef.current = JSON.stringify(fresh.deck);
            commitDraft(fresh.id, merged);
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
  }, [setLecture, commitDraft]);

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
      setError(null);
      commitDraft(currentLecture.id, { ...currentDraft, local: nextDeck });
    },
    [commitDraft]
  );

  const acceptMine = useCallback(() => {
    const currentLecture = lectureRef.current;
    const currentDraft = draftRef.current;
    if (!currentLecture || !currentDraft) return;
    setError(null);
    commitDraft(currentLecture.id, keepMine(currentDraft));
  }, [commitDraft]);

  const acceptServerForConflicted = useCallback(() => {
    const currentLecture = lectureRef.current;
    const currentDraft = draftRef.current;
    if (!currentLecture || !currentDraft) return;
    setError(null);
    commitDraft(currentLecture.id, discardConflicted(currentDraft));
  }, [commitDraft]);

  const resetToServer = useCallback(() => {
    const currentLecture = lectureRef.current;
    if (!currentLecture?.deck) return;
    setError(null);
    lastServerDeckRef.current = JSON.stringify(currentLecture.deck);
    commitDraft(currentLecture.id, startDraft(currentLecture.deck));
  }, [commitDraft]);

  return {
    deck: activeDraft?.local ?? lecture?.deck ?? null,
    dirty,
    saving,
    error,
    conflicts,
    hasConflict,
    change,
    flush,
    getContentVersion: () => lectureRef.current?.content_version ?? 0,
    keepMine: acceptMine,
    discardConflicted: acceptServerForConflicted,
    resetToServer,
  };
}

export type DeckDraftState = ReturnType<typeof useDeckDraft>;
