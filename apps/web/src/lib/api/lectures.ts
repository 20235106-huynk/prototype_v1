/** Bài giảng, dàn ý và các lần AI chạy (spec/06 mục 1.6). */
import type {
  CancelledRun,
  CreateLecturePayload,
  Lecture,
  LectureEstimate,
  LectureSummary,
  RunAccepted,
  RunPayload,
  SaveOutlinePayload,
  UpdateLecturePayload,
  VideoCustomization,
} from "@lecture/design-system";
import { apiFetch, json } from "./client";

export function createLecture(token: string, payload: CreateLecturePayload) {
  return apiFetch<Lecture>("/lectures", json("POST", payload), token);
}

export function listLectures(token: string) {
  return apiFetch<LectureSummary[]>("/lectures", {}, token);
}

export function getLecture(token: string, id: string, signal?: AbortSignal) {
  return apiFetch<Lecture>(`/lectures/${id}`, { signal }, token);
}

export function updateLecture(token: string, id: string, payload: UpdateLecturePayload) {
  return apiFetch<Lecture>(`/lectures/${id}`, json("PATCH", payload), token);
}

/** Phí cập nhật video tùy vào giọng và tốc độ; không gửi thì tính theo lựa chọn đang lưu. */
export function getEstimate(
  token: string,
  id: string,
  video?: Pick<VideoCustomization, "voice" | "speech_rate">
) {
  const query = video
    ? `?${new URLSearchParams({ voice: video.voice, speech_rate: String(video.speech_rate) })}`
    : "";
  return apiFetch<LectureEstimate>(`/lectures/${id}/estimate${query}`, {}, token);
}

export function proposeOutline(token: string, id: string, payload: RunPayload = {}) {
  return apiFetch<RunAccepted>(`/lectures/${id}/outline`, json("POST", payload), token);
}

export function saveOutline(token: string, id: string, payload: SaveOutlinePayload) {
  return apiFetch<Lecture>(`/lectures/${id}/outline`, json("PUT", payload), token);
}

export function createSlides(token: string, id: string) {
  return apiFetch<RunAccepted>(`/lectures/${id}/slides`, { method: "POST" }, token);
}

export function quickCreate(token: string, id: string) {
  return apiFetch<RunAccepted>(`/lectures/${id}/quick-create`, { method: "POST" }, token);
}

export function cancelRun(token: string, id: string, jobId: string) {
  return apiFetch<CancelledRun>(`/lectures/${id}/runs/${jobId}/cancel`, { method: "POST" }, token);
}

export function duplicateLecture(token: string, id: string) {
  return apiFetch<Lecture>(`/lectures/${id}/duplicate`, { method: "POST" }, token);
}

export function deleteLecture(token: string, id: string) {
  return apiFetch<void>(`/lectures/${id}`, { method: "DELETE" }, token);
}
