"use client";

/** Nạp chương trình bằng một trong ba cách: tải file, dán chữ, hoặc nhập tay. */
import React, { FormEvent, useState } from "react";
import type { CreateCurriculumPayload } from "@lecture/design-system";
import { Button, FieldLabel, Input, Textarea } from "@/ui";

type Mode = "file" | "text" | "manual";

const MODES: { id: Mode; label: string }[] = [
  { id: "file", label: "Tải file" },
  { id: "text", label: "Dán chữ" },
  { id: "manual", label: "Nhập tay" },
];

export function CurriculumImportForm({
  busy,
  onSubmit,
}: {
  busy: boolean;
  onSubmit: (input: CreateCurriculumPayload) => void;
}) {
  const [mode, setMode] = useState<Mode>("file");
  const [name, setName] = useState("");
  const [file, setFile] = useState<File>();
  const [pageStart, setPageStart] = useState("");
  const [pageEnd, setPageEnd] = useState("");
  const [text, setText] = useState("");
  const isPdf = file?.name.toLowerCase().endsWith(".pdf") ?? false;

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const input: CreateCurriculumPayload = { name };
    if (mode === "file") {
      input.file = file;
      if (isPdf) {
        input.page_start = pageStart ? Number(pageStart) : undefined;
        input.page_end = pageEnd ? Number(pageEnd) : undefined;
      }
    }
    if (mode === "text") input.pasted_text = text;
    onSubmit(input);
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3 border-t border-border pt-3">
      <div>
        <FieldLabel htmlFor="curriculum-name">Tên chương trình mới</FieldLabel>
        <Input
          id="curriculum-name"
          maxLength={200}
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
      </div>
      <fieldset className="flex flex-wrap gap-4 text-sm">
        <legend className="mb-1.5 text-xs font-medium text-fg-secondary">Cách nạp</legend>
        {MODES.map((option) => (
          <label key={option.id} className="flex cursor-pointer items-center gap-2">
            <input
              type="radio"
              name="curriculum-mode"
              checked={mode === option.id}
              onChange={() => {
                setMode(option.id);
                // Ô chọn file được dựng lại trống, nên bỏ file đã chọn.
                setFile(undefined);
              }}
              className="accent-[var(--ds-brand)]"
            />
            {option.label}
          </label>
        ))}
      </fieldset>
      {mode === "file" && (
        <div>
          <FieldLabel htmlFor="curriculum-file" hint=".xlsx, .docx, .pdf, .txt, .md">
            File phân phối chương trình
          </FieldLabel>
          <Input
            id="curriculum-file"
            type="file"
            accept=".xlsx,.docx,.pdf,.txt,.md"
            onChange={(e) => setFile(e.target.files?.[0])}
            required
          />
        </div>
      )}
      {mode === "file" && isPdf && (
        <div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <FieldLabel htmlFor="curriculum-page-start">Trang đầu</FieldLabel>
              <Input
                id="curriculum-page-start"
                type="number"
                min={1}
                value={pageStart}
                onChange={(e) => setPageStart(e.target.value)}
              />
            </div>
            <div>
              <FieldLabel htmlFor="curriculum-page-end">Trang cuối</FieldLabel>
              <Input
                id="curriculum-page-end"
                type="number"
                min={1}
                value={pageEnd}
                onChange={(e) => setPageEnd(e.target.value)}
              />
            </div>
          </div>
          <p className="mt-1 text-xs text-fg-muted">
            Bỏ trống cả hai để đọc cả file. File dài quá thì hệ thống sẽ báo để bạn chọn trang.
          </p>
        </div>
      )}
      {mode === "text" && (
        <div>
          <FieldLabel htmlFor="curriculum-text">Chữ chép từ kế hoạch dạy học</FieldLabel>
          <Textarea
            id="curriculum-text"
            rows={5}
            value={text}
            onChange={(e) => setText(e.target.value)}
            required
          />
        </div>
      )}
      <Button type="submit" loading={busy}>
        Thêm chương trình
      </Button>
    </form>
  );
}
