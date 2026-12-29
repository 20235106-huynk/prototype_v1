/** Danh sách cách đọc riêng của tài khoản. */
import type {
  CreatePronunciationPayload,
  Pronunciation,
  UpdatePronunciationPayload,
} from "@lecture/design-system";
import { apiFetch, json } from "./client";

export function listPronunciations(token: string): Promise<Pronunciation[]> {
  return apiFetch<Pronunciation[]>("/pronunciations", {}, token);
}

export function createPronunciation(
  token: string,
  payload: CreatePronunciationPayload
): Promise<Pronunciation> {
  return apiFetch<Pronunciation>("/pronunciations", json("POST", payload), token);
}

export function updatePronunciation(
  token: string,
  id: string,
  payload: UpdatePronunciationPayload
): Promise<Pronunciation> {
  return apiFetch<Pronunciation>(`/pronunciations/${id}`, json("PATCH", payload), token);
}

export function deletePronunciation(token: string, id: string): Promise<void> {
  return apiFetch<void>(`/pronunciations/${id}`, { method: "DELETE" }, token);
}
