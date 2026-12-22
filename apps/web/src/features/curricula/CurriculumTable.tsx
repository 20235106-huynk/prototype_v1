"use client";

/** Bảng các bài trong một chương trình dạy, cho giáo viên sửa trước khi duyệt. */
import React from "react";
import type { CurriculumItem } from "@lecture/design-system";
import { Input } from "@/ui";

export interface CurriculumTableProps {
  items: CurriculumItem[];
  onChange: (items: CurriculumItem[]) => void;
}

export function CurriculumTable({ items, onChange }: CurriculumTableProps) {
  function updateItem(id: string, patch: Partial<CurriculumItem>) {
    onChange(items.map((item) => (item.id === id ? { ...item, ...patch } : item)));
  }

  // TODO(PR-FE-16): Sửa được số tiết và yêu cầu cần đạt; thêm, xóa dòng khi nhập tay.
  // TODO(PR-FE-16): Đánh dấu ô trống mà AI không tìm thấy trong file.
  return (
    <table className="w-full text-sm">
      <thead className="text-left text-xs text-fg-muted">
        <tr>
          <th>Chủ đề</th>
          <th>Tên bài</th>
          <th>Số tiết</th>
          <th>Yêu cầu cần đạt</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.id}>
            <td>
              <Input
                aria-label="Chủ đề"
                value={item.topic}
                onChange={(e) => updateItem(item.id, { topic: e.target.value })}
              />
            </td>
            <td>
              <Input
                aria-label="Tên bài"
                value={item.lesson_title}
                onChange={(e) => updateItem(item.id, { lesson_title: e.target.value })}
              />
            </td>
            <td>{item.periods}</td>
            <td>{item.objectives.join("; ")}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
