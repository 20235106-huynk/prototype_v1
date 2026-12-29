import React, { createContext, useContext } from "react";

export type SlideTextKind = "text" | "multiline" | "formula";

export interface SlideTextProps {
  /** Vị trí trong slide, ví dụ "bullets.0"; trong khối chuyên môn thì tính từ khối đó. */
  path: string;
  /** Chữ gốc giáo viên sửa. */
  value: string | null | undefined;
  kind?: SlideTextKind;
  /** Công thức đứng riêng một dòng. */
  block?: boolean;
  /** Phần nhìn thấy khi khác chữ gốc: công thức đã vẽ, nhãn mặc định... */
  children?: React.ReactNode;
}

export interface SlideTextEditorProps extends Omit<SlideTextProps, "value" | "kind"> {
  value: string;
  kind: SlideTextKind;
}

/** Màn soạn slide đặt ô sửa chữ vào đây. Trình chiếu, ảnh thu nhỏ và video để trống. */
export const SlideTextEditorContext =
  createContext<React.ComponentType<SlideTextEditorProps> | null>(null);

const ScopeContext = createContext("");

/** Thêm tiền tố vào path của mọi SlideText bên trong, ví dụ "elements.0". */
export function SlideTextScope({ path, children }: { path: string; children: React.ReactNode }) {
  return <ScopeContext.Provider value={`${path}.`}>{children}</ScopeContext.Provider>;
}

/** Một đoạn chữ trên slide. Không có trình sửa thì chỉ vẽ chữ, không thêm thẻ nào. */
export function SlideText({ path, value, kind = "text", block, children }: SlideTextProps) {
  const Editor = useContext(SlideTextEditorContext);
  const scope = useContext(ScopeContext);
  if (!Editor) return <>{children ?? value}</>;
  return (
    <Editor path={scope + path} value={value ?? ""} kind={kind} block={block}>
      {children}
    </Editor>
  );
}
