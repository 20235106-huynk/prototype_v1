/**
 * Đọc và sửa chữ trên slide theo vị trí ("title", "bullets.0", "elements.1.items.0.text").
 * Hàm thuần, không phụ thuộc React để Node test chạy thẳng.
 */
import type { SlideElement, SlideSpec } from "@lecture/design-system";
import {
  addItem,
  findFieldSpec,
  formForElement,
  itemTitle,
  removeItem,
  setField,
} from "./element-form.ts";
import type { AddablePart } from "./inspector.ts";

const SLIDE_LISTS = { bullets: 8, left_column: 6, right_column: 6 } as const;
type SlideListKey = keyof typeof SLIDE_LISTS;

const OPTIONAL_FIELDS = ["subtitle", "callout", "formula_latex", "code_block"] as const;

const FIELD_LABELS: Record<string, string> = {
  title: "Tiêu đề",
  subtitle: "Dòng mô tả phụ",
  callout: "Dòng ghi nhớ",
  formula_latex: "Công thức",
  code_block: "Đoạn mã",
  bullets: "Ý",
  left_column: "Cột trái, ý",
  right_column: "Cột phải, ý",
};

export interface TextList {
  /** Phần đứng trước số thứ tự, ví dụ "bullets" hoặc "elements.0.items". */
  path: string;
  index: number;
  count: number;
  canAdd: boolean;
  canRemove: boolean;
  /** Mỗi mục là một dòng chữ nên Enter tách được thành mục mới. */
  canSplit: boolean;
  canMoveUp: boolean;
  canMoveDown: boolean;
}

/** Xóa hết chữ thì: bỏ trống ô, bỏ cả mục, hay giữ chữ cũ vì ô này bắt buộc. */
export type EmptyRule = "clear" | "remove" | "keep";

const isSlideList = (key: string): key is SlideListKey => key in SLIDE_LISTS;

function elementAt(slide: SlideSpec, parts: readonly string[]): SlideElement | undefined {
  return parts[0] === "elements" ? slide.elements?.[Number(parts[1])] : undefined;
}

function itemsOf(element: SlideElement, list: string): unknown[] {
  const items = (element as unknown as Record<string, unknown>)[list];
  return Array.isArray(items) ? items : [];
}

function withElement(slide: SlideSpec, index: number, element: SlideElement): SlideSpec {
  return {
    ...slide,
    elements: (slide.elements ?? []).map((item, i) => (i === index ? element : item)),
  };
}

export function readText(slide: SlideSpec, path: string): string {
  const value = path
    .split(".")
    .reduce<unknown>((node, key) => (node as Record<string, unknown> | undefined)?.[key], slide);
  return typeof value === "string" ? value : "";
}

/** Bản sao của mảng sau khi bỏ và chèn, chạy được trên trình duyệt chưa có toSpliced. */
function spliced<T>(items: readonly T[], at: number, remove: number, ...added: T[]): T[] {
  return [...items.slice(0, at), ...added, ...items.slice(at + remove)];
}

export function writeText(slide: SlideSpec, path: string, text: string): SlideSpec {
  const parts = path.split(".");
  const element = elementAt(slide, parts);
  if (element) {
    return withElement(slide, Number(parts[1]), setField(element, parts.slice(2).join("."), text));
  }
  const [key, index] = parts;
  if (isSlideList(key)) {
    return { ...slide, [key]: slide[key].map((line, i) => (i === Number(index) ? text : line)) };
  }
  const optional = (OPTIONAL_FIELDS as readonly string[]).includes(key);
  return { ...slide, [key]: optional && !text ? null : text };
}

/** Danh sách chứa đoạn chữ này, null nếu nó đứng riêng. */
export function listOf(slide: SlideSpec, path: string): TextList | null {
  const parts = path.split(".");
  const element = elementAt(slide, parts);
  if (element) {
    const form = formForElement(element);
    const spec = form?.lists.find((list) => list.path === parts[2]);
    if (!spec) return null;
    const index = Number(parts[3]);
    const count = itemsOf(element, spec.path).length;
    return {
      path: parts.slice(0, 3).join("."),
      index,
      count,
      canAdd: count < spec.max,
      canRemove: count > spec.min,
      // Đáp án trắc nghiệm gắn với đáp án đúng nên chỉ thêm hoặc xóa, không tách.
      canSplit: spec.fields[0].path === "" && element.type !== "mini_quiz",
      canMoveUp: index > 0,
      canMoveDown: index < count - 1,
    };
  }
  const [key, indexStr] = parts;
  if (!isSlideList(key)) return null;
  const index = Number(indexStr);
  const count = slide[key].length;
  return {
    path: key,
    index,
    count,
    canAdd: count < SLIDE_LISTS[key],
    canRemove: true,
    canSplit: true,
    canMoveUp: index > 0,
    canMoveDown: index < count - 1,
  };
}

export function emptyRule(slide: SlideSpec, path: string): EmptyRule {
  const parts = path.split(".");
  const element = elementAt(slide, parts);
  const list = listOf(slide, path);
  if (!element) {
    if (list) return "remove";
    return path === "title" ? "keep" : "clear";
  }
  const form = formForElement(element);
  if (!form) return "keep";
  const field = findFieldSpec(form, parts.slice(2));
  if (field && !field.required) return "clear";
  return list?.canRemove && parts.length === 4 ? "remove" : "keep";
}

/**
 * Thay một dòng bằng nhiều dòng, dùng khi bấm Enter hoặc dán nhiều dòng.
 * Quá số mục cho phép thì trả null để nơi gọi giữ nguyên.
 */
export function replaceLine(slide: SlideSpec, path: string, lines: string[]): SlideSpec | null {
  const list = listOf(slide, path);
  if (!list?.canSplit) return null;
  const parts = path.split(".");
  const element = elementAt(slide, parts);
  if (!element) {
    const key = list.path as SlideListKey;
    if (list.count - 1 + lines.length > SLIDE_LISTS[key]) return null;
    return { ...slide, [key]: spliced(slide[key], list.index, 1, ...lines) };
  }
  const form = formForElement(element);
  const spec = form?.lists.find((item) => item.path === parts[2]);
  if (!spec) return null;
  if (list.count - 1 + lines.length > spec.max) return null;
  // Khối không nhận dòng trống, nên dòng mới có sẵn chữ mẫu.
  const filled = lines.map((line) => line || String(spec.createItem(element)));
  return withElement(slide, Number(parts[1]), {
    ...element,
    [spec.path]: spliced(itemsOf(element, spec.path), list.index, 1, ...filled),
  } as SlideElement);
}

/** Backspace ở đầu dòng: nối dòng này vào dòng trên, trả về chỗ đặt con trỏ. */
export function joinLineUp(
  slide: SlideSpec,
  path: string,
  text: string
): { slide: SlideSpec; path: string; caret: number } | null {
  const list = listOf(slide, path);
  if (!list?.canSplit || !list.canRemove || list.index === 0) return null;
  const above = `${list.path}.${list.index - 1}`;
  const aboveText = readText(slide, above);
  return {
    slide: writeText(removeFromList(slide, path), above, aboveText + text),
    path: above,
    caret: aboveText.length,
  };
}

/** Thêm một mục; trả về slide mới và vị trí để đặt con trỏ. */
export function addToList(slide: SlideSpec, path: string): { slide: SlideSpec; path: string } | null {
  const list = listOf(slide, path);
  if (!list?.canAdd) return null;
  const parts = path.split(".");
  const element = elementAt(slide, parts);
  if (!element) {
    const key = list.path as SlideListKey;
    const at = list.index + 1;
    return { slide: { ...slide, [key]: spliced(slide[key], at, 0, "") }, path: `${key}.${at}` };
  }
  const field = parts.slice(4).join(".");
  return {
    slide: withElement(slide, Number(parts[1]), addItem(element, parts[2])),
    path: `${list.path}.${list.count}${field && `.${field}`}`,
  };
}

export function removeFromList(slide: SlideSpec, path: string): SlideSpec {
  const list = listOf(slide, path);
  if (!list?.canRemove) return slide;
  const parts = path.split(".");
  const element = elementAt(slide, parts);
  if (element) {
    return withElement(slide, Number(parts[1]), removeItem(element, parts[2], list.index));
  }
  const key = list.path as SlideListKey;
  return { ...slide, [key]: spliced(slide[key], list.index, 1) };
}

/** Chữ mẫu khi thêm một phần mới; con trỏ chọn sẵn để giáo viên gõ đè. */
const SAMPLE_TEXT: Record<Exclude<AddablePart, SlideListKey>, string> = {
  subtitle: "Dòng mô tả phụ",
  callout: "Điều cần ghi nhớ",
  formula_latex: "a^2 + b^2 = c^2",
  code_block: 'print("Xin chào")',
};

/** Thêm một phần chữ từ cột phải; null khi danh sách đã đủ số ý. */
export function addPart(
  slide: SlideSpec,
  part: AddablePart
): { slide: SlideSpec; path: string } | null {
  if (!isSlideList(part)) return { slide: { ...slide, [part]: SAMPLE_TEXT[part] }, path: part };
  const count = slide[part].length;
  if (count >= SLIDE_LISTS[part]) return null;
  return { slide: { ...slide, [part]: [...slide[part], ""] }, path: `${part}.${count}` };
}

function swapped<T>(items: readonly T[], a: number, b: number): T[] {
  const next = [...items];
  [next[a], next[b]] = [next[b], next[a]];
  return next;
}

function moveLine(slide: SlideSpec, path: string, delta: -1 | 1): SlideSpec {
  const list = listOf(slide, path);
  if (!list || (delta === -1 ? !list.canMoveUp : !list.canMoveDown)) return slide;
  const from = list.index;
  const to = from + delta;
  const parts = path.split(".");
  const element = elementAt(slide, parts);
  if (!element) {
    const key = list.path as SlideListKey;
    return { ...slide, [key]: swapped(slide[key], from, to) };
  }
  const listKey = parts[2];
  const nextElement: Record<string, unknown> = {
    ...element,
    [listKey]: swapped(itemsOf(element, listKey), from, to),
  };
  // Đổi chỗ đáp án thì chỉ số đáp án đúng đi theo đáp án đó.
  if (element.type === "mini_quiz" && listKey === "options") {
    if (element.correct_index === from) nextElement.correct_index = to;
    else if (element.correct_index === to) nextElement.correct_index = from;
  }
  return withElement(slide, Number(parts[1]), nextElement as unknown as SlideElement);
}

/** Đổi chỗ một ý với ý đứng trên nó. */
export function moveLineUp(slide: SlideSpec, path: string): SlideSpec {
  return moveLine(slide, path, -1);
}

/** Đổi chỗ một ý với ý đứng dưới nó. */
export function moveLineDown(slide: SlideSpec, path: string): SlideSpec {
  return moveLine(slide, path, 1);
}

/** Tên đọc cho trình đọc màn hình. */
export function textLabel(slide: SlideSpec, path: string): string {
  const parts = path.split(".");
  const element = elementAt(slide, parts);
  if (!element) {
    const label = FIELD_LABELS[parts[0]] ?? "Chữ trên slide";
    return parts[1] ? `${label} ${Number(parts[1]) + 1}` : label;
  }
  const form = formForElement(element);
  if (!form) return "Chữ trên slide";
  const field = findFieldSpec(form, parts.slice(2));
  const list = form.lists.find((item) => item.path === parts[2]);
  const item = list ? itemTitle(list, Number(parts[3])) : "";
  if (!field || (list && field.path === "")) return item || "Chữ trên slide";
  return item ? `${item}, ${field.label.toLowerCase()}` : field.label;
}
