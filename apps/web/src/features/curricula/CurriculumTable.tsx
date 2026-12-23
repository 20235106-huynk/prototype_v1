"use client";

/** Bảng các bài trong một chương trình dạy, cho giáo viên sửa trước khi duyệt. */
import React, { memo, useCallback, useEffect, useRef, useState } from "react";
import { Button, Input, Textarea } from "@/ui";
import { emptyRow, type Row } from "./table-draft";

type Field = "topic" | "lessonTitle" | "periods" | "objectives" | "pageLabel";

const COLUMNS: { field: Field; label: string; width: string; maxLength?: number }[] = [
  { field: "topic", label: "Chủ đề", width: "min-w-40", maxLength: 255 },
  { field: "lessonTitle", label: "Tên bài", width: "min-w-56", maxLength: 255 },
  { field: "periods", label: "Số tiết", width: "w-20", maxLength: 3 },
  { field: "objectives", label: "Yêu cầu cần đạt", width: "min-w-64" },
  { field: "pageLabel", label: "Trang nguồn", width: "w-28", maxLength: 64 },
];

export function CurriculumTable({
  rows,
  onChange,
}: {
  rows: Row[];
  onChange: (rows: Row[]) => void;
}) {
  /** Dòng vừa thêm, để đưa con trỏ vào ô đầu của nó. */
  const [addedKey, setAddedKey] = useState("");
  const addButton = useRef<HTMLButtonElement>(null);

  // Hai hàm truyền xuống từng dòng phải giữ nguyên giữa các lần vẽ, nên đọc bảng mới nhất qua ref.
  const latest = useRef({ rows, onChange });
  useEffect(() => {
    latest.current = { rows, onChange };
  }, [rows, onChange]);

  const setCell = useCallback((key: string, field: Field, value: string) => {
    const table = latest.current;
    table.onChange(table.rows.map((row) => (row.key === key ? { ...row, [field]: value } : row)));
  }, []);

  const addRow = () => {
    const row = emptyRow();
    setAddedKey(row.key);
    onChange([...rows, row]);
  };

  const removeRow = useCallback((key: string, button: HTMLButtonElement) => {
    // Nút vừa bấm sắp biến mất: chuyển focus sang nút Xóa của dòng kế tiếp, hết dòng thì nút Thêm.
    const nextRow = button.closest("tr")?.nextElementSibling;
    (nextRow?.querySelector("button") ?? addButton.current)?.focus();
    const table = latest.current;
    table.onChange(table.rows.filter((row) => row.key !== key));
  }, []);

  return (
    <div className="space-y-2">
      <p className="text-xs text-fg-muted">
        Ô viền vàng là ô còn trống: AI không tìm thấy trong file, hoặc bạn chưa nhập. Yêu cầu cần
        đạt: mỗi dòng một ý.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="sr-only">Các bài trong chương trình</caption>
          <thead className="text-left text-xs text-fg-muted">
            <tr>
              {COLUMNS.map((column) => (
                <th key={column.field} scope="col" className="px-1 pb-1">
                  {column.label}
                </th>
              ))}
              <th scope="col">
                <span className="sr-only">Xóa dòng</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <TableRow
                key={row.key}
                row={row}
                index={index}
                justAdded={row.key === addedKey}
                onCell={setCell}
                onRemove={removeRow}
              />
            ))}
          </tbody>
        </table>
      </div>
      <Button ref={addButton} type="button" size="sm" variant="secondary" onClick={addRow}>
        Thêm dòng
      </Button>
    </div>
  );
}

/** Một dòng. Dùng memo để bảng dài vài trăm dòng chỉ vẽ lại dòng đang gõ. */
const TableRow = memo(function TableRow({
  row,
  index,
  justAdded,
  onCell,
  onRemove,
}: {
  row: Row;
  index: number;
  justAdded: boolean;
  onCell: (key: string, field: Field, value: string) => void;
  onRemove: (key: string, button: HTMLButtonElement) => void;
}) {
  return (
    <tr className="align-top">
      {COLUMNS.map(({ field, label, width, maxLength }) => {
        const empty = !row[field].trim();
        const cell = {
          "aria-label": `${label}, dòng ${index + 1}`,
          value: row[field],
          maxLength,
          placeholder: empty ? "Trống" : undefined,
          className: empty ? "!border-warning" : "",
        };
        return (
          <td key={field} className={`p-1 ${width}`}>
            {field === "objectives" ? (
              <Textarea
                {...cell}
                rows={2}
                onChange={(e) => onCell(row.key, field, e.target.value)}
              />
            ) : (
              <Input
                {...cell}
                inputMode={field === "periods" ? "numeric" : undefined}
                autoFocus={field === "topic" && justAdded}
                onChange={(e) => onCell(row.key, field, e.target.value)}
              />
            )}
          </td>
        );
      })}
      <td className="p-1">
        <Button
          type="button"
          size="sm"
          variant="ghost"
          aria-label={`Xóa dòng ${index + 1}`}
          onClick={(e) => onRemove(row.key, e.currentTarget)}
        >
          Xóa
        </Button>
      </td>
    </tr>
  );
});
