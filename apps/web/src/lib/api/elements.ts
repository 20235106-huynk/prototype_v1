/** Kho hình minh họa tái sử dụng (spec/04 mục 4–5). */
import type { ElementPage } from "@lecture/design-system";
import { apiFetch } from "./client";

export function listElements(token: string, query = "", signal?: AbortSignal) {
  const qs = query ? `?${query}` : "";
  return apiFetch<ElementPage>(`/elements${qs}`, { signal }, token);
}
