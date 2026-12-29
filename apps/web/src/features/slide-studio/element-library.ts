/** Hàm thuần cho bộ lọc, phân trang và chọn môn trong kho hình (PR-LIB-06). */
import type { ElementKind } from "@lecture/design-system";

export const PAGE_SIZE = 24;

export interface ElementQueryOptions {
  subjectPack?: string;
  kind?: ElementKind | "";
  q?: string;
  limit?: number;
  offset?: number;
}

export interface SubjectChoice {
  value: string;
  label: string;
}

/** Tạo chuỗi query cho GET /elements, bỏ các bộ lọc đang trống. */
export function elementQuery(options: ElementQueryOptions = {}): string {
  const params = new URLSearchParams();
  const subjectPack = options.subjectPack?.trim();
  if (subjectPack) params.set("subject_pack", subjectPack);
  if (options.kind) params.set("kind", options.kind);
  const q = options.q?.trim();
  if (q) params.set("q", q);
  params.set("limit", String(options.limit ?? PAGE_SIZE));
  params.set("offset", String(options.offset ?? 0));
  return params.toString();
}

/** Nối trang kết quả mới vào danh sách cũ, giữ nguyên thứ tự và bỏ hình trùng id. */
export function mergePage<T extends { id: string }>(
  prev: readonly T[],
  next: readonly T[]
): T[] {
  const seen = new Set(prev.map((item) => item.id));
  const merged = [...prev];
  for (const item of next) {
    if (seen.has(item.id)) continue;
    seen.add(item.id);
    merged.push(item);
  }
  return merged;
}

/** Danh sách chọn môn học: môn của bài đứng đầu, kế đến là tất cả rồi các môn khác. */
export function subjectChoices(
  packs: readonly { id: string; name: string }[],
  currentPackId: string
): SubjectChoice[] {
  const current = packs.find((pack) => pack.id === currentPackId);
  const choices: SubjectChoice[] = [];
  if (currentPackId) {
    choices.push({
      value: currentPackId,
      label: current ? `${current.name} (môn của bài)` : "Môn của bài",
    });
  }
  choices.push({ value: "", label: "Tất cả các môn" });
  for (const pack of packs) {
    if (pack.id === currentPackId) continue;
    choices.push({ value: pack.id, label: pack.name });
  }
  return choices;
}
