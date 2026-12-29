/** Lời đọc, video và link chia sẻ (spec/06 mục 1.6). */
import type {
  CreateVideoPayload,
  NarrationPayload,
  NarrationPreview,
  NarrationPreviewPayload,
  RunAccepted,
  SceneAudioResponse,
  ShareLink,
  VideoCustomization,
} from "@lecture/design-system";
import { apiFetch, apiFetchBlob, json } from "./client";

export function writeNarration(token: string, id: string, payload: NarrationPayload = {}) {
  return apiFetch<RunAccepted>(`/lectures/${id}/narration`, json("POST", payload), token);
}

export function previewNarration(token: string, id: string, payload: NarrationPreviewPayload) {
  return apiFetch<NarrationPreview>(
    `/lectures/${id}/narration/preview`,
    json("POST", payload),
    token
  );
}

export function getSceneAudio(
  token: string,
  id: string,
  video?: Pick<VideoCustomization, "voice" | "speech_rate">,
  signal?: AbortSignal
) {
  const query = video
    ? `?${new URLSearchParams({
        voice: video.voice,
        speech_rate: String(video.speech_rate),
      }).toString()}`
    : "";
  return apiFetch<SceneAudioResponse>(
    `/lectures/${id}/narration/audio${query}`,
    { signal },
    token
  );
}

export function createVideo(token: string, id: string, payload: CreateVideoPayload) {
  return apiFetch<RunAccepted>(`/lectures/${id}/videos`, json("POST", payload), token);
}

export function downloadVideo(token: string, id: string) {
  return apiFetchBlob(`/lectures/${id}/video.mp4`, token);
}

export function enableShare(token: string, id: string) {
  return apiFetch<ShareLink>(`/lectures/${id}/share`, { method: "PUT" }, token);
}

export function disableShare(token: string, id: string) {
  return apiFetch<void>(`/lectures/${id}/share`, { method: "DELETE" }, token);
}
