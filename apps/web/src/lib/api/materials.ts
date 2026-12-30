/** Tài liệu đầu vào (spec/06 mục 1.5). */
import type { Material, PageThumbnail, ReadPagesPayload } from "@lecture/design-system";
import { apiFetch, apiFetchBlob, form, json } from "./client";

export function uploadMaterial(token: string, files: File | File[]) {
  if (Array.isArray(files)) {
    if (files.length === 1) {
      return apiFetch<Material>("/materials/upload", form({ file: files[0] }), token);
    }
    return apiFetch<Material>("/materials/upload", form({ files }), token);
  }
  return apiFetch<Material>("/materials/upload", form({ file: files }), token);
}

export function readMaterialPages(token: string, id: string, range: ReadPagesPayload) {
  return apiFetch<Material>(`/materials/${id}/pages`, json("POST", range), token);
}

export function getPagePreview(token: string, id: string, page: number) {
  return apiFetchBlob(`/materials/${id}/pages/${page}/preview`, token);
}

export function getPageThumbnails(token: string, id: string, pageStart: number) {
  return apiFetch<PageThumbnail[]>(`/materials/${id}/thumbnails?page_start=${pageStart}`, {}, token);
}

export function listMaterials(token: string) {
  return apiFetch<Material[]>("/materials", {}, token);
}

export function getMaterial(token: string, id: string) {
  return apiFetch<Material>(`/materials/${id}`, {}, token);
}

export function deleteMaterial(token: string, id: string) {
  return apiFetch<void>(`/materials/${id}`, { method: "DELETE" }, token);
}
