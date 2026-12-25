import React from "react";
import { Alert } from "@/ui";

/** Những thứ tài liệu nên có theo tiêu chuẩn môn mà đang thiếu. Chỉ nhắc, không chặn. */
export function MissingInputs({ items }: { items: string[] }) {
  if (items.length === 0) return null;
  return (
    <Alert variant="warning" title="Tài liệu còn thiếu">
      {items.join(", ")}. Bạn vẫn soạn tiếp được.
    </Alert>
  );
}
