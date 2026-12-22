"use client";

/** Các ô thông tin tiết dạy, dùng cho cả lúc tạo bài và lúc sửa lại. */
import React from "react";
import type { SubjectPackInfo } from "@lecture/design-system";
import { CheckboxField, FieldLabel, Input, Select, Textarea } from "@/ui";
import { AdvancedOptions } from "./AdvancedOptions";
import type { LessonValues } from "./lesson-values";

export function LessonFields({
  values,
  packs,
  onChange,
}: {
  values: LessonValues;
  packs: SubjectPackInfo[];
  onChange: (values: LessonValues) => void;
}) {
  const set = (patch: Partial<LessonValues>) => onChange({ ...values, ...patch });

  // TODO(PR-FE-16): Thêm ô chọn chương trình và bài; chọn xong điền sẵn, vẫn cho nhập tay.
  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <FieldLabel htmlFor="grade">Lớp</FieldLabel>
          <Input
            id="grade"
            value={values.gradeLevel}
            onChange={(e) => set({ gradeLevel: e.target.value })}
            placeholder="Ví dụ: Lớp 10"
          />
        </div>
        <div>
          <FieldLabel htmlFor="title" hint="Bỏ trống để lấy theo tên file">
            Tên bài
          </FieldLabel>
          <Input id="title" value={values.title} onChange={(e) => set({ title: e.target.value })} />
        </div>
        <div>
          <FieldLabel htmlFor="minutes">Số phút</FieldLabel>
          <Input
            id="minutes"
            type="number"
            min={5}
            max={240}
            value={values.durationMinutes}
            onChange={(e) => set({ durationMinutes: Number(e.target.value) })}
            required
          />
        </div>
        <div>
          <FieldLabel htmlFor="subject">Môn học</FieldLabel>
          <Select
            id="subject"
            value={values.subjectPack}
            onChange={(e) => set({ subjectPack: e.target.value })}
          >
            {packs.length === 0 && <option value={values.subjectPack}>Tổng quát</option>}
            {packs.map((pack) => (
              <option key={pack.id} value={pack.id}>
                {pack.name}
              </option>
            ))}
          </Select>
        </div>
      </div>
      <div>
        <FieldLabel htmlFor="objectives" hint="Không bắt buộc, mỗi dòng một ý">
          Yêu cầu cần đạt
        </FieldLabel>
        <Textarea
          id="objectives"
          rows={3}
          value={values.objectives}
          onChange={(e) => set({ objectives: e.target.value })}
        />
      </div>
      <CheckboxField
        checked={values.includeImages}
        onChange={(includeImages) => set({ includeImages })}
        label="Chừa chỗ cho hình minh họa"
      />
      <AdvancedOptions values={values} onChange={onChange} />
    </div>
  );
}
