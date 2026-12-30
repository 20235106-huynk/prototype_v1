"use client";

/** Nhóm nút thao tác với một dòng trong danh sách (Thêm ý, Đưa lên, Đưa xuống, Xóa). */
import React from "react";
import { Button } from "@/ui";
import type { TextList } from "./slide-text";

export interface LineToolsProps {
  path: string;
  line: TextList;
  /** Cỡ chạm tối thiểu 44px cho khay trên màn hình hẹp. */
  touch?: boolean;
  onAdd: () => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onRemove: () => void;
}

export function LineTools({
  path,
  line,
  touch = false,
  onAdd,
  onMoveUp,
  onMoveDown,
  onRemove,
}: LineToolsProps): React.JSX.Element {
  const sizeClass = touch ? "min-h-11 min-w-11" : "";

  return (
    <>
      <Button
        type="button"
        size="sm"
        variant="secondary"
        disabled={!line.canAdd}
        onClick={onAdd}
        className={sizeClass}
      >
        {path.startsWith("elements.") ? "Thêm mục" : "Thêm ý"}
      </Button>
      <div className="inline-flex">
        <Button
          type="button"
          size="sm"
          variant="secondary"
          aria-label="Đưa lên"
          title="Đưa lên"
          disabled={!line.canMoveUp}
          onClick={onMoveUp}
          className={`rounded-r-none px-2 ${sizeClass}`}
        >
          <svg className="h-4 w-4" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <path
              d="M8 13V3M4 7l4-4 4 4"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </Button>
        <Button
          type="button"
          size="sm"
          variant="secondary"
          aria-label="Đưa xuống"
          title="Đưa xuống"
          disabled={!line.canMoveDown}
          onClick={onMoveDown}
          className={`-ml-px rounded-l-none px-2 ${sizeClass}`}
        >
          <svg className="h-4 w-4" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <path
              d="M8 3v10M4 9l4 4 4-4"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </Button>
      </div>
      <Button
        type="button"
        size="sm"
        variant="secondary"
        disabled={!line.canRemove}
        onClick={onRemove}
        className={sizeClass}
      >
        Xóa
      </Button>
    </>
  );
}
