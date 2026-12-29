"use client";

/** Một phần của dàn ý: các ô sửa được, trang nguồn và nút đổi thứ tự, xóa. */
import React from "react";
import type { OutlineSection, SourceSection } from "@lecture/design-system";
import { Button, CheckboxField, FieldLabel, Input, Select, Textarea } from "@/ui";
import { describeSources, hasMissingSources } from "./describe-sources";

const ACTIVITIES = [
  { value: "opening", label: "Mở đầu" },
  { value: "knowledge", label: "Kiến thức mới" },
  { value: "practice", label: "Luyện tập" },
  { value: "application", label: "Vận dụng" },
];

export interface OutlineSectionCardProps {
  section: OutlineSection;
  index: number;
  count: number;
  objectives: string[];
  sources: SourceSection[];
  onChange: (changes: Partial<OutlineSection>) => void;
  onMove: (to: number) => void;
  onRemove: () => void;
}

/** id của nút đổi thứ tự, để giữ con trỏ bàn phím đi theo phần vừa chuyển. */
export function moveButtonId(index: number, direction: "up" | "down") {
  return `outline-${direction}-${index}`;
}

/** id của ô tên phần, để đặt con trỏ bàn phím sau khi xóa một phần. */
export function titleInputId(index: number) {
  return `outline-title-${index}`;
}

export function OutlineSectionCard({
  section,
  index,
  count,
  objectives,
  sources,
  onChange,
  onMove,
  onRemove,
}: OutlineSectionCardProps) {
  const id = (field: string) => `outline-${field}-${index}`;
  const name = `phần ${index + 1}`;
  // Ý đã sửa hoặc xóa ở bước Chuẩn bị vẫn vào lời nhắc soạn slide, nên phải hiện để bỏ được.
  const removed = section.objectives.filter((o) => !objectives.includes(o));
  const choices = [...objectives, ...new Set(removed)];

  const toggleObjective = (objective: string, checked: boolean) =>
    onChange({
      objectives: checked
        ? [...section.objectives, objective]
        : section.objectives.filter((o) => o !== objective),
    });

  return (
    <li className="space-y-3 rounded-xl border border-border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold">Phần {index + 1}</span>
        <div className="flex gap-1">
          <Button
            id={moveButtonId(index, "up")}
            type="button"
            variant="ghost"
            size="sm"
            aria-label={`Đưa ${name} lên`}
            title="Đưa lên"
            disabled={index === 0}
            onClick={() => onMove(index - 1)}
          >
            ↑
          </Button>
          <Button
            id={moveButtonId(index, "down")}
            type="button"
            variant="ghost"
            size="sm"
            aria-label={`Đưa ${name} xuống`}
            title="Đưa xuống"
            disabled={index === count - 1}
            onClick={() => onMove(index + 1)}
          >
            ↓
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={`Xóa ${name}`}
            disabled={count === 1}
            onClick={onRemove}
          >
            Xóa
          </Button>
        </div>
      </div>

      <div>
        <FieldLabel htmlFor={titleInputId(index)}>Tên phần</FieldLabel>
        <Input
          id={titleInputId(index)}
          value={section.title}
          maxLength={200}
          onChange={(e) => onChange({ title: e.target.value })}
        />
      </div>
      <div className="grid gap-3 sm:grid-cols-[1fr_8rem]">
        <div>
          <FieldLabel htmlFor={id("activity")}>Loại hoạt động</FieldLabel>
          <Select
            id={id("activity")}
            value={section.activity}
            onChange={(e) => onChange({ activity: e.target.value })}
          >
            {!ACTIVITIES.some((a) => a.value === section.activity) && (
              <option value={section.activity}>Chưa chọn</option>
            )}
            {ACTIVITIES.map((a) => (
              <option key={a.value} value={a.value}>
                {a.label}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <FieldLabel htmlFor={id("minutes")}>Số phút</FieldLabel>
          <Input
            id={id("minutes")}
            type="number"
            min={0}
            value={section.minutes || ""}
            onChange={(e) => onChange({ minutes: Math.max(0, Math.floor(Number(e.target.value))) })}
          />
        </div>
      </div>
      <div>
        <FieldLabel htmlFor={id("goal")}>Mục tiêu của phần</FieldLabel>
        <Textarea
          id={id("goal")}
          rows={2}
          value={section.learning_goal}
          onChange={(e) => onChange({ learning_goal: e.target.value })}
        />
      </div>
      {choices.length > 0 && (
        <fieldset className="flex flex-col gap-1.5">
          <legend className="mb-1 text-xs font-medium text-fg-secondary">
            Yêu cầu cần đạt phần này phụ trách
          </legend>
          {choices.map((objective) => (
            <CheckboxField
              key={objective}
              label={
                objectives.includes(objective)
                  ? objective
                  : `${objective} (không còn trong bước Chuẩn bị)`
              }
              checked={section.objectives.includes(objective)}
              onChange={(checked) => toggleObjective(objective, checked)}
            />
          ))}
        </fieldset>
      )}
      <p className="text-xs text-fg-muted">
        {describeSources(section.source_section_ids, sources)}
      </p>
      {hasMissingSources(section.source_section_ids, sources) && (
        <p className="text-xs text-fg-muted">
          Phần này có nguồn cũ nằm ngoài khoảng trang (hoặc tài liệu) đang chọn. Nguồn đó sẽ bị bỏ
          khi lưu.
        </p>
      )}
    </li>
  );
}
