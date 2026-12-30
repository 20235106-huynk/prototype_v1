/**
 * Cổng để gói môn thêm khối slide (spec/decisions/008). Phần máy chủ của khối là BlockModule
 * trong apps/api/app/ports/contract.py, cùng `type`.
 */
import type { ComponentType } from "react";
import type { ElementRenderContext } from "../components/elements/StemElements";

/** Khối của gói môn. Tên luôn có dạng "<gói>.<khối>", nên không trùng 19 khối có sẵn. */
export interface PackElement {
  type: `${string}.${string}`;
  [field: string]: unknown;
}

export interface BlockProblem {
  /** Vị trí ô, ví dụ "notes.0.text". */
  path: string;
  message: string;
  /** false: chỉ nhắc cạnh ô, vẫn lưu được. Mặc định là chặn lưu vì máy chủ sẽ từ chối. */
  blocking?: boolean;
}

/** Core lo tự lưu, Hoàn tác và nút Xóa khối. */
export interface BlockEditorProps<T extends PackElement = PackElement> {
  value: T;
  problems: readonly BlockProblem[];
  onChange: (next: T) => void;
}

export interface BlockModule<T extends PackElement = PackElement> {
  type: T["type"];
  label: string;
  description: string;
  /** Khối mới khi giáo viên bấm Thêm. */
  create: () => T;
  /** Dữ liệu máy chủ gửi về có đúng dạng của khối không. */
  accepts: (value: PackElement) => value is T;
  Canvas: ComponentType<{ element: T; ctx: ElementRenderContext }>;
  /** Chiều cao ước tính (px ở khung 1920×1080, cỡ chữ gốc), để core chọn cỡ chữ vừa slide. */
  height: (element: T, width: number) => number;
  /** Chữ thường của khối, dùng khi không vẽ được. */
  text: (element: T) => string[];
  problems?: (value: T) => BlockProblem[];
  Editor?: ComponentType<BlockEditorProps<T>>;
}

/** Khai một khối với kiểu riêng của nó rồi đưa vào danh sách chung. */
export function defineBlock<T extends PackElement>(module: BlockModule<T>): BlockModule {
  // Core chỉ gọi module sau khi `accepts` xác nhận đúng kiểu T.
  return module as unknown as BlockModule;
}

const modules = new Map<string, BlockModule>();

/** Gọi một lần ở điểm khởi động của web và renderer. Gọi lại thì thay toàn bộ danh sách. */
export function installBlockModules(next: readonly BlockModule[]): void {
  const types = new Set(next.map((module) => module.type));
  if (types.size !== next.length) throw new Error("Hai khối của gói môn cùng tên.");
  modules.clear();
  for (const module of next) modules.set(module.type, module);
}

export function blockModule(type: string): BlockModule | undefined {
  return modules.get(type);
}

export function installedBlockModules(): BlockModule[] {
  return [...modules.values()];
}
