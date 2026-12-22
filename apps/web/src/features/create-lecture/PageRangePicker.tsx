"use client";

/** Chọn trang đầu và trang cuối của phần tài liệu cần dạy (bước Chuẩn bị). */
import React from "react";
import { Alert, FieldLabel, Input } from "@/ui";

const MAX_PAGES = 30;

export interface PageRangePickerProps {
  pageCount: number;
  pageStart: number;
  pageEnd: number;
  onChange: (pageStart: number, pageEnd: number) => void;
}

export function PageRangePicker({
  pageCount,
  pageStart,
  pageEnd,
  onChange,
}: PageRangePickerProps) {
  const tooLong = pageEnd - pageStart + 1 > MAX_PAGES;

  // TODO(PR-FE-10): Hiện ảnh nhỏ của trang đầu và trang cuối để giáo viên xác nhận đúng khoảng.
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-3">
        <div>
          <FieldLabel htmlFor="page-start">Trang đầu</FieldLabel>
          <Input
            id="page-start"
            type="number"
            min={1}
            max={pageCount}
            value={pageStart}
            onChange={(e) => onChange(Number(e.target.value), pageEnd)}
          />
        </div>
        <div>
          <FieldLabel htmlFor="page-end">Trang cuối</FieldLabel>
          <Input
            id="page-end"
            type="number"
            min={1}
            max={pageCount}
            value={pageEnd}
            onChange={(e) => onChange(pageStart, Number(e.target.value))}
          />
        </div>
      </div>
      {tooLong && <Alert variant="warning">Chỉ chọn tối đa {MAX_PAGES} trang.</Alert>}
    </div>
  );
}
