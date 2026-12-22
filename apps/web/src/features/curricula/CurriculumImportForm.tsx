"use client";

/** Nạp chương trình: tải file, dán chữ, hoặc chỉ đặt tên để nhập tay. */
import React, { FormEvent, useState } from "react";
import type { CreateCurriculumPayload } from "@lecture/design-system";
import { Button, FieldLabel, Input, Textarea } from "@/ui";

export type CurriculumImport = CreateCurriculumPayload;

export function CurriculumImportForm({
  busy,
  onSubmit,
}: {
  busy: boolean;
  onSubmit: (input: CurriculumImport) => void;
}) {
  const [input, setInput] = useState<CurriculumImport>({ name: "" });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onSubmit(input);
  }

  // TODO(PR-FE-16): Chọn khoảng trang cho file; hỏi lại trạng thái khi hệ thống đang tách bảng.
  return (
    <form onSubmit={handleSubmit} className="space-y-3 border-t border-border pt-3">
      <div>
        <FieldLabel htmlFor="curriculum-name">Tên chương trình mới</FieldLabel>
        <Input
          id="curriculum-name"
          value={input.name}
          onChange={(e) => setInput({ ...input, name: e.target.value })}
          required
        />
      </div>
      <div>
        <FieldLabel htmlFor="curriculum-file" hint="Không bắt buộc (.xlsx, .docx, .pdf, .txt, .md)">
          File phân phối chương trình
        </FieldLabel>
        <Input
          id="curriculum-file"
          type="file"
          accept=".xlsx,.docx,.pdf,.txt,.md"
          onChange={(e) => setInput({ ...input, file: e.target.files?.[0] })}
        />
      </div>
      <div>
        <FieldLabel htmlFor="curriculum-text" hint="Không bắt buộc">
          Hoặc dán chữ vào đây
        </FieldLabel>
        <Textarea
          id="curriculum-text"
          rows={3}
          value={input.pasted_text ?? ""}
          onChange={(e) => setInput({ ...input, pasted_text: e.target.value })}
        />
      </div>
      <Button type="submit" loading={busy}>
        Thêm chương trình
      </Button>
    </form>
  );
}
