"use client";

/**
 * Tải giọng đọc đã lưu cho từng cảnh để xem trước mà không tự tạo giọng mới.
 * URL ký có hạn 3 giờ nên sau 60 phút sẽ xin URL mới khi quay lại tab hoặc bấm phát.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import type { SceneAudio } from "@lecture/design-system";
import { getSceneAudio } from "@/lib/api";
import { mergeSceneAudio } from "./scene-plan";

const DEBOUNCE_MS = 300;
const URL_STALE_MS = 60 * 60 * 1000;

export interface UseSceneAudioParams {
  token: string;
  lectureId: string;
  contentVersion: number;
  voice: string;
  speechRate: number;
  enabled: boolean;
}

export interface UseSceneAudioResult {
  audioBySlideId: Record<string, SceneAudio>;
  loading: boolean;
  error: string | null;
  refresh: () => void;
  refreshIfStale: () => void;
}

export function useSceneAudio({
  token,
  lectureId,
  contentVersion,
  voice,
  speechRate,
  enabled,
}: UseSceneAudioParams): UseSceneAudioResult {
  const [audioBySlideId, setAudioBySlideId] = useState<Record<string, SceneAudio>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const requestSeqRef = useRef(0);
  const controllerRef = useRef<AbortController | null>(null);
  const hasLoadedLectureRef = useRef<string | null>(null);
  const prevReloadTickRef = useRef(0);
  const fetchedAtRef = useRef<number | null>(null);

  const refresh = useCallback(() => {
    setReloadTick((tick) => tick + 1);
  }, []);

  const refreshIfStale = useCallback(() => {
    if (!enabled) return;
    if (fetchedAtRef.current !== null && Date.now() - fetchedAtRef.current >= URL_STALE_MS) {
      setReloadTick((tick) => tick + 1);
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled || !token || !lectureId) {
      controllerRef.current?.abort();
      controllerRef.current = null;
      setLoading(false);
      return;
    }

    const isInitialForLecture = hasLoadedLectureRef.current !== lectureId;
    const isManualRefresh = reloadTick !== prevReloadTickRef.current;
    prevReloadTickRef.current = reloadTick;

    if (isInitialForLecture) {
      fetchedAtRef.current = null;
      setAudioBySlideId({});
    }

    const delay = isInitialForLecture || isManualRefresh ? 0 : DEBOUNCE_MS;

    const runFetch = () => {
      controllerRef.current?.abort();
      const controller = new AbortController();
      controllerRef.current = controller;
      const seq = requestSeqRef.current + 1;
      requestSeqRef.current = seq;
      setLoading(true);

      getSceneAudio(token, lectureId, { voice, speech_rate: speechRate }, controller.signal)
        .then((response) => {
          if (controller.signal.aborted || requestSeqRef.current !== seq) return;
          hasLoadedLectureRef.current = lectureId;
          const now = Date.now();
          const isStale =
            fetchedAtRef.current !== null && now - fetchedAtRef.current >= URL_STALE_MS;
          const hasAnyAudio = response.scenes.some(
            (scene) =>
              Boolean(scene.audio_url) || scene.sentences?.some((item) => Boolean(item.audio_url))
          );

          setAudioBySlideId((prev) =>
            mergeSceneAudio(isStale || isInitialForLecture ? {} : prev, response.scenes)
          );
          if (!hasAnyAudio) {
            fetchedAtRef.current = null;
          } else if (isStale || isInitialForLecture || fetchedAtRef.current === null) {
            fetchedAtRef.current = now;
          }
          setError(null);
        })
        .catch((err: unknown) => {
          if (controller.signal.aborted || requestSeqRef.current !== seq) return;
          if (err instanceof DOMException && err.name === "AbortError") return;
          setError("Không tải được giọng đọc đã lưu. Bạn vẫn có thể xem trước không tiếng.");
        })
        .finally(() => {
          if (requestSeqRef.current === seq) {
            setLoading(false);
          }
        });
    };

    if (delay === 0) {
      runFetch();
      return () => {
        controllerRef.current?.abort();
      };
    }

    const timer = window.setTimeout(runFetch, delay);
    return () => {
      window.clearTimeout(timer);
      controllerRef.current?.abort();
    };
  }, [token, lectureId, contentVersion, voice, speechRate, enabled, reloadTick]);

  // Khi quay lại tab mà URL ký đã giữ quá 60 phút thì tải lại để tránh hết hạn giữa chừng.
  useEffect(() => {
    if (!enabled || typeof document === "undefined") return;
    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") {
        refreshIfStale();
      }
    };
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => document.removeEventListener("visibilitychange", onVisibilityChange);
  }, [enabled, refreshIfStale]);

  return { audioBySlideId, loading, error, refresh, refreshIfStale };
}
