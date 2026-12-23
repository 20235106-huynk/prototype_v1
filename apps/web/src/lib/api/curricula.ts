/** Chương trình dạy (spec/06 mục 1.4). */
import type {
  CreateCurriculumPayload,
  Curriculum,
  CurriculumDetail,
  ExtractionQuota,
  UpdateCurriculumPayload,
} from "@lecture/design-system";
import { apiFetch, form, json } from "./client";

export function listCurricula(token: string) {
  return apiFetch<Curriculum[]>("/curricula", {}, token);
}

export function getExtractionQuota(token: string) {
  return apiFetch<ExtractionQuota>("/curricula/quota", {}, token);
}

export function createCurriculum(token: string, payload: CreateCurriculumPayload) {
  return apiFetch<CurriculumDetail>("/curricula", form({ ...payload }), token);
}

export function getCurriculum(token: string, id: string) {
  return apiFetch<CurriculumDetail>(`/curricula/${id}`, {}, token);
}

export function updateCurriculum(token: string, id: string, payload: UpdateCurriculumPayload) {
  return apiFetch<CurriculumDetail>(`/curricula/${id}`, json("PUT", payload), token);
}

export function deleteCurriculum(token: string, id: string) {
  return apiFetch<void>(`/curricula/${id}`, { method: "DELETE" }, token);
}
