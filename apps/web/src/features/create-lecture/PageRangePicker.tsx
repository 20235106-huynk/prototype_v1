"use client";

/** Chọn trang đầu và trang cuối của phần tài liệu cần dạy (bước Chuẩn bị). */
import React from "react";
import type { Material } from "@lecture/design-system";
import { Alert, FieldLabel, Input } from "@/ui";
import { PagePreview } from "./PagePreview";
import {
  canPreview,
  isPageInFile,
  pageRangeProblem,
  type PageSelection,
} from "./page-range";

export function PageRangePicker({
  material,
  pages,
  onChange,
}: {
  material: Material;
  pages: PageSelection;
  onChange: (pages: PageSelection) => void;
}) {
  const { pageStart, pageEnd } = pages;
  const problem = pageRangeProblem(pages, material.page_count);
  const inFile = (page: number) => isPageInFile(page, material.page_count);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <div>
          <FieldLabel htmlFor="page-start">Trang đầu</FieldLabel>
          <Input
            id="page-start"
            type="number"
            min={1}
            max={material.page_count}
            value={pageStart || ""}
            onChange={(e) => onChange({ pageStart: Number(e.target.value), pageEnd })}
          />
        </div>
        <div>
          <FieldLabel htmlFor="page-end">Trang cuối</FieldLabel>
          <Input
            id="page-end"
            type="number"
            min={1}
            max={material.page_count}
            value={pageEnd || ""}
            onChange={(e) => onChange({ pageStart, pageEnd: Number(e.target.value) })}
          />
        </div>
      </div>
      {problem && <Alert variant="warning">{problem}</Alert>}
      {canPreview(material.filename) && (
        <div className="grid grid-cols-2 gap-3">
          {inFile(pageStart) && (
            <PagePreview materialId={material.id} page={pageStart} label="Trang đầu" />
          )}
          {inFile(pageEnd) && (
            <PagePreview materialId={material.id} page={pageEnd} label="Trang cuối" />
          )}
        </div>
      )}
    </div>
  );
}
