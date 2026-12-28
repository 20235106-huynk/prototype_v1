/** Sửa slide, hình và tải PowerPoint (spec/06 mục 1.6). */
import type {
  AttachImagePayload,
  CreateImagesPayload,
  Lecture,
  RunAccepted,
  SaveDeckPayload,
  SlideSource,
  UpdateFigurePayload,
} from "@lecture/design-system";
import { apiFetch, apiFetchBlob, form, json } from "./client";

export function saveDeck(token: string, id: string, payload: SaveDeckPayload) {
  return apiFetch<Lecture>(`/lectures/${id}/deck`, json("PATCH", payload), token);
}

export function restoreDeck(token: string, id: string) {
  return apiFetch<Lecture>(`/lectures/${id}/deck/restore`, { method: "POST" }, token);
}

export function rewriteSlide(token: string, id: string, slideId: string) {
  return apiFetch<RunAccepted>(
    `/lectures/${id}/slides/${slideId}/rewrite`,
    { method: "POST" },
    token
  );
}

export function restoreSlide(token: string, id: string, slideId: string) {
  return apiFetch<Lecture>(
    `/lectures/${id}/slides/${slideId}/restore`,
    { method: "POST" },
    token
  );
}

export function createImages(token: string, id: string, payload: CreateImagesPayload) {
  return apiFetch<RunAccepted>(`/lectures/${id}/images`, json("POST", payload), token);
}

// TODO(PR-LIB-06): Thêm hàm tìm hình trong kho (GET /elements).
export function attachImage(
  token: string,
  id: string,
  slideId: string,
  payload: AttachImagePayload
) {
  return apiFetch<Lecture>(
    `/lectures/${id}/slides/${slideId}/image`,
    { ...form({ ...payload }), method: "PUT" },
    token
  );
}

export function removeImage(token: string, id: string, slideId: string) {
  return apiFetch<Lecture>(
    `/lectures/${id}/slides/${slideId}/image`,
    { method: "DELETE" },
    token
  );
}

export function updateFigure(
  token: string,
  id: string,
  slideId: string,
  payload: UpdateFigurePayload
) {
  return apiFetch<Lecture>(
    `/lectures/${id}/slides/${slideId}/figure`,
    json("PUT", payload),
    token
  );
}

export function getSlideSources(token: string, id: string, slideId: string) {
  return apiFetch<SlideSource[]>(`/lectures/${id}/slides/${slideId}/sources`, {}, token);
}

export function downloadPptx(token: string, id: string) {
  return apiFetchBlob(`/lectures/${id}/export.pptx`, token);
}
