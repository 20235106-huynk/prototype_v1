"use client";

/** Tiến độ đọc nền của tài liệu, và nút đọc lại khi lỗi. Tài liệu đã sẵn sàng thì không hiện gì. */
import React from "react";
import type { Material } from "@lecture/design-system";
import { readMaterialPages } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Progress } from "@/ui";
import { useMaterialPolling } from "./use-material-polling";

export function MaterialReading({
  material,
  onUpdate,
}: {
  material: Material;
  onUpdate: (material: Material) => void;
}) {
  const { token } = useAuth();
  const problem = useMaterialPolling(material, onUpdate);
  const { busy, error, run } = useAction();
  const progress = material.indexing_progress;
  if (material.indexing_status === "ready" || !progress) return null;

  const { page_start, page_end, ocr_done: done, ocr_total: total } = progress;

  if (material.indexing_status === "failed") {
    const readAgain = () =>
      run(async () =>
        onUpdate(await readMaterialPages(token, material.id, { page_start, page_end }))
      );
    return (
      <Alert variant="danger" title={`Chưa đọc được trang ${page_start} đến ${page_end}`}>
        <p>
          {material.indexing_error} Bạn không phải tải file lại.
          {done > 0 && ` ${done} trang đã quét xong được giữ lại.`}
        </p>
        {error && <p>{error}</p>}
        <Button
          type="button"
          size="sm"
          variant="secondary"
          className="mt-2"
          loading={busy}
          onClick={readAgain}
        >
          Đọc lại
        </Button>
      </Alert>
    );
  }

  return (
    <div className="space-y-2 rounded-xl border border-border bg-canvas-subtle p-4">
      <p role="status" className="text-sm font-medium text-fg">
        {done < total
          ? `Đang quét chữ trong tài liệu: ${done}/${total} trang.`
          : "Đã quét xong, đang lập mục lục."}
      </p>
      <Progress value={(done / total) * 100} label="Tiến độ quét tài liệu" />
      <p className="text-sm text-fg-secondary">
        Bạn cứ điền tiếp thông tin, hoặc đóng trang rồi quay lại sau. Hệ thống vẫn đọc tiếp.
      </p>
      {problem && <p className="text-sm text-warning">{problem}</p>}
    </div>
  );
}
