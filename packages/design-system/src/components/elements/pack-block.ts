/**
 * Hàm thuần xử lý khối của gói môn: kiểm tra dạng, gom chữ dự phòng và đọc chiều cao.
 * Không phụ thuộc React để Node test chạy thẳng.
 */
import {
  blockModule,
  type BlockModule,
  type PackElement,
} from "../../ports/blocks.ts";

const MAX_DEPTH = 6;
const MAX_LINES = 50;

/** Gọi `module.accepts` an toàn; lỗi từ gói môn được coi là không khớp. */
export function packAccepts(mod: BlockModule, element: PackElement): boolean {
  try {
    return Boolean(mod.accepts(element));
  } catch {
    return false;
  }
}

function collectLeafTokens(value: unknown, depth: number, out: string[]): void {
  if (depth > MAX_DEPTH || out.length >= MAX_LINES || value === null || value === undefined) {
    return;
  }
  if (typeof value === "string") {
    const trimmed = value.trim();
    if (trimmed) out.push(trimmed);
    return;
  }
  if (typeof value === "number") {
    if (Number.isFinite(value)) out.push(String(value));
    return;
  }
  if (Array.isArray(value)) {
    for (const item of value) {
      if (out.length >= MAX_LINES) break;
      collectLeafTokens(item, depth + 1, out);
    }
    return;
  }
  if (typeof value === "object") {
    for (const entry of Object.values(value as Record<string, unknown>)) {
      if (out.length >= MAX_LINES) break;
      collectLeafTokens(entry, depth + 1, out);
    }
  }
}

function walkValue(value: unknown, depth: number, lines: string[]): void {
  if (depth > MAX_DEPTH || lines.length >= MAX_LINES || value === null || value === undefined) {
    return;
  }
  if (typeof value === "string") {
    const trimmed = value.trim();
    if (trimmed) lines.push(trimmed);
    return;
  }
  if (typeof value === "number") {
    if (Number.isFinite(value)) lines.push(String(value));
    return;
  }
  if (Array.isArray(value)) {
    for (const item of value) {
      if (lines.length >= MAX_LINES) break;
      if (item !== null && typeof item === "object" && !Array.isArray(item)) {
        const parts: string[] = [];
        collectLeafTokens(item, depth + 1, parts);
        if (parts.length > 0) lines.push(parts.join(" · "));
      } else {
        walkValue(item, depth + 1, lines);
      }
    }
    return;
  }
  if (typeof value === "object") {
    for (const [key, entry] of Object.entries(value as Record<string, unknown>)) {
      if (lines.length >= MAX_LINES) break;
      if (depth === 0 && key === "type") continue;
      walkValue(entry, depth + 1, lines);
    }
  }
}

/** Gom chữ đọc được từ dữ liệu thô của khối gói môn (bỏ qua trường `type`). */
export function collectPackText(element: PackElement): string[] {
  const lines: string[] = [];
  walkValue(element, 0, lines);
  return lines;
}

/** Lấy các dòng chữ dự phòng cho khối gói môn: ưu tiên `module.text`, lỗi thì gom từ dữ liệu. */
export function packElementLines(element: PackElement): string[] {
  const mod = blockModule(element.type);
  if (mod && packAccepts(mod, element)) {
    try {
      const lines = mod
        .text(element)
        .map((line) => (typeof line === "string" ? line.trim() : ""))
        .filter(Boolean);
      if (lines.length > 0) return lines;
    } catch {
      // Gói môn báo lỗi thì rơi về gom chữ từ dữ liệu thô.
    }
  }
  return collectPackText(element);
}

/** Đọc chiều cao (px ở khung 1920, cỡ chữ gốc) từ gói môn; null nếu không có hoặc lỗi. */
export function packElementModuleHeight(element: PackElement, width: number): number | null {
  const mod = blockModule(element.type);
  if (!mod || !packAccepts(mod, element)) return null;
  try {
    const height = mod.height(element, width);
    if (typeof height === "number" && Number.isFinite(height) && height > 0) {
      return height;
    }
  } catch {
    // Gói môn báo lỗi thì dùng chiều cao thẻ chữ dự phòng.
  }
  return null;
}
