"use client";

/** Màn hình "Chương trình của tôi": nạp, xem lại và duyệt chương trình dạy. */
import React from "react";
import type { Curriculum, CurriculumItem } from "@lecture/design-system";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle } from "@/ui";
import { CurriculumTable } from "./CurriculumTable";

export interface CurriculumManagerProps {
  curriculum: Curriculum;
  items: CurriculumItem[];
  onItemsChange: (items: CurriculumItem[]) => void;
  onApprove: () => void;
}

export function CurriculumManager({
  curriculum,
  items,
  onItemsChange,
  onApprove,
}: CurriculumManagerProps) {
  // TODO(PR-FE-16): Thêm ba cách nạp: tải file, dán chữ, nhập tay.
  return (
    <Card>
      <CardHeader>
        <CardTitle>{curriculum.name}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {curriculum.status === "failed" && (
          <Alert variant="danger">{curriculum.error_message}</Alert>
        )}
        {/* Tách bảng lỗi thì giáo viên vẫn nhập tay được ngay tại đây. */}
        <CurriculumTable items={items} onChange={onItemsChange} />
        <Button type="button" disabled={curriculum.status === "extracting"} onClick={onApprove}>
          Dùng chương trình này
        </Button>
      </CardContent>
    </Card>
  );
}
