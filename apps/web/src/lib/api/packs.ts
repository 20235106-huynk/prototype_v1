/** Ví credit và gói môn học (spec/06 mục 1.3). */
import type {
  CreditOverview,
  GeneratePackDraftPayload,
  SaveCustomPackPayload,
  SubjectPackDraft,
  SubjectPackInfo,
} from "@lecture/design-system";
import { apiFetch, json } from "./client";

export function getCredits(token: string) {
  return apiFetch<CreditOverview>("/credits", {}, token);
}

export function listSubjectPacks(token?: string) {
  return apiFetch<SubjectPackInfo[]>("/packs", {}, token);
}

export function generatePackDraft(token: string, payload: GeneratePackDraftPayload) {
  return apiFetch<SubjectPackDraft>("/packs/generate-draft", json("POST", payload), token);
}

export function createCustomPack(token: string, payload: SaveCustomPackPayload) {
  return apiFetch<SubjectPackInfo>("/packs", json("POST", payload), token);
}

export function updateCustomPack(token: string, slug: string, payload: SaveCustomPackPayload) {
  return apiFetch<SubjectPackInfo>(
    `/packs/${encodeURIComponent(slug)}`,
    json("PUT", payload),
    token
  );
}

export function deleteCustomPack(token: string, slug: string) {
  return apiFetch<void>(`/packs/${encodeURIComponent(slug)}`, { method: "DELETE" }, token);
}
