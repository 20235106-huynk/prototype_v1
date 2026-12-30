"use client";

/** Cột phải trang Tài liệu: Kế hoạch dạy (đổi theo gói môn) và cài đặt Slide. */
import React from "react";
import {
  SLIDE_THEME_LIST,
  SLIDE_THEME_PRESETS,
  type DetailLevel,
  type PackActivity,
  type PackOption,
  type SlideCustomization,
  type SlideThemeName,
  type SubjectPackInfo,
} from "@lecture/design-system";
import { FieldLabel, Input, Select, Textarea } from "@/ui";
import type { LessonValues } from "./lesson-values";
import {
  ABILITY_LEVELS,
  applyActivityMinuteStep,
  applyDurationChange,
  applyLessonTypeChange,
  applyPackOptionChange,
  applySubjectChange,
  canAdjustActivity,
  displayedActivityMinutes,
  findPack,
  optionDisplayValue,
  optionsForLessonType,
  packLessonTypes,
  selectedLessonType,
} from "./pack-choices";

const DETAIL_LEVELS: readonly { value: DetailLevel; label: string }[] = [
  { value: "concise", label: "Ngắn gọn" },
  { value: "balanced", label: "Vừa phải" },
  { value: "detailed", label: "Chi tiết" },
];

const LANGUAGES: readonly { value: string; label: string }[] = [
  { value: "vi", label: "Tiếng Việt" },
  { value: "en", label: "Tiếng Anh" },
];

const ACTIVITY_TINT: Record<PackActivity["role"], string> = {
  opening: "bg-brand-subtle",
  knowledge: "bg-accent-subtle",
  practice: "bg-success-subtle",
  application: "bg-surface-muted",
};

function SegmentedButtons<T extends string | boolean>({
  options,
  value,
  onSelect,
  compact = false,
  disabled = false,
}: {
  options: readonly { value: T; label: string }[];
  value: T;
  onSelect: (value: T) => void;
  compact?: boolean;
  disabled?: boolean;
}) {
  return (
    <div className="flex w-full">
      {options.map((item, index) => {
        const active = item.value === value;
        const first = index === 0;
        const last = index === options.length - 1;
        const rounded = first
          ? last
            ? "rounded-lg"
            : "rounded-l-lg"
          : last
            ? "rounded-r-lg -ml-px"
            : "-ml-px";
        return (
          <button
            key={String(item.value)}
            type="button"
            disabled={disabled}
            aria-pressed={active}
            onClick={() => onSelect(item.value)}
            className={`min-w-0 ${options.length > 4 ? "flex-auto" : "flex-1"} cursor-pointer truncate border px-1.5 py-1.5 text-center transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
              compact ? "text-xs" : "text-[13px]"
            } ${rounded} ${
              active
                ? "relative z-10 border-brand-text bg-brand-subtle font-semibold text-brand-text"
                : "border-border-strong bg-surface text-fg hover:bg-surface-muted"
            }`}
            title={item.label}
          >
            {item.label}
          </button>
        );
      })}
    </div>
  );
}

function PackOptionControl({
  option,
  values,
  pack,
  disabled,
  onChange,
}: {
  option: PackOption;
  values: LessonValues;
  pack: SubjectPackInfo;
  disabled?: boolean;
  onChange: (values: LessonValues) => void;
}) {
  const current = optionDisplayValue(option, values.packOptions);

  if (option.kind === "single") {
    return (
      <div className="min-w-0 flex-1">
        <FieldLabel className="!mb-1">{option.label}</FieldLabel>
        <SegmentedButtons
          compact
          disabled={disabled}
          options={option.choices}
          value={String(current ?? "")}
          onSelect={(next) => onChange(applyPackOptionChange(values, option, next, pack))}
        />
      </div>
    );
  }

  if (option.kind === "toggle") {
    return (
      <div className="min-w-0 flex-1">
        <FieldLabel className="!mb-1">{option.label}</FieldLabel>
        <SegmentedButtons
          compact
          disabled={disabled}
          options={[
            { value: true, label: "Có" },
            { value: false, label: "Không" },
          ]}
          value={Boolean(current)}
          onSelect={(next) => onChange(applyPackOptionChange(values, option, next, pack))}
        />
      </div>
    );
  }

  const inputId = `pack-opt-${option.id}`;
  return (
    <div className="min-w-0 flex-1">
      <FieldLabel htmlFor={inputId} className="!mb-1">
        {option.label}
      </FieldLabel>
      <Input
        id={inputId}
        type="number"
        min={option.minimum ?? 0}
        max={option.maximum ?? undefined}
        placeholder="Tự động"
        disabled={disabled}
        value={typeof current === "number" ? current : ""}
        onChange={(e) => {
          const raw = e.target.value.trim();
          const next = raw === "" ? null : Number(raw);
          onChange(applyPackOptionChange(values, option, next, pack));
        }}
        className="!py-1.5"
      />
    </div>
  );
}

export function LessonFields({
  values,
  packs,
  disabled = false,
  curriculumAction,
  curriculumPanel,
  onChange,
}: {
  values: LessonValues;
  packs: SubjectPackInfo[];
  disabled?: boolean;
  /** Nút "Lấy từ chương trình" đặt ngang tiêu đề Kế hoạch dạy. */
  curriculumAction?: React.ReactNode;
  /** Khung chọn bài trong chương trình khi giáo viên mở. */
  curriculumPanel?: React.ReactNode;
  onChange: (values: LessonValues) => void;
}) {
  const set = (patch: Partial<LessonValues>) => onChange({ ...values, ...patch });
  const slide = values.renderOptions.slide;
  const setSlide = (patch: Partial<SlideCustomization>) =>
    onChange({
      ...values,
      renderOptions: { ...values.renderOptions, slide: { ...slide, ...patch } },
    });

  const pack = findPack(packs, values.subjectPack);
  const lessonTypes = packLessonTypes(pack);
  const activeLessonType = selectedLessonType(pack, values.lessonTypeId);
  const visibleOptions = optionsForLessonType(pack, values.lessonTypeId);
  const minutesMap = activeLessonType
    ? displayedActivityMinutes(activeLessonType, values.activityMinutes, values.durationMinutes)
    : null;

  const activeThemeLabel =
    SLIDE_THEME_LIST.find((theme) => theme.name === slide.theme_name)?.label ?? "Theo môn";
  const missingPackOption = packs.length > 0 && !pack && values.subjectPack;

  return (
    <div className="flex flex-col gap-3.5">
      <section className="flex flex-col gap-2.5">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-fg">Kế hoạch dạy</h3>
          {curriculumAction}
        </div>

        {curriculumPanel}

        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-[1.6fr_0.75fr_1.3fr_0.65fr]">
          <div>
            <FieldLabel htmlFor="title" className="!mb-1">
              Tên bài
            </FieldLabel>
            <Input
              id="title"
              value={values.title}
              disabled={disabled}
              onChange={(e) => set({ title: e.target.value })}
              placeholder="Lấy theo tài liệu"
              className="!py-1.5"
            />
          </div>
          <div>
            <FieldLabel htmlFor="grade" className="!mb-1">
              Lớp
            </FieldLabel>
            <Input
              id="grade"
              value={values.gradeLevel}
              disabled={disabled}
              onChange={(e) => set({ gradeLevel: e.target.value })}
              placeholder="Lớp 10"
              className="!py-1.5"
            />
          </div>
          <div>
            <FieldLabel htmlFor="subject" className="!mb-1">
              Môn học
            </FieldLabel>
            <Select
              id="subject"
              value={values.subjectPack}
              disabled={disabled}
              onChange={(e) => onChange(applySubjectChange(values, e.target.value, packs))}
              className="!py-1.5"
            >
              {packs.length === 0 && <option value={values.subjectPack}>Tổng quát</option>}
              {missingPackOption && (
                <option value={values.subjectPack}>Môn không còn dùng</option>
              )}
              {packs.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <FieldLabel htmlFor="minutes" className="!mb-1">
              Số phút
            </FieldLabel>
            <Input
              id="minutes"
              type="number"
              min={5}
              max={240}
              value={values.durationMinutes}
              disabled={disabled}
              onChange={(e) =>
                onChange(
                  applyDurationChange(
                    { ...values, minutesTyped: true },
                    Number(e.target.value)
                  )
                )
              }
              required
              className="!py-1.5"
            />
          </div>
        </div>

        <div
          className={`grid gap-2.5 ${
            lessonTypes.length > 0 ? "grid-cols-1 sm:grid-cols-[1.35fr_1fr]" : "grid-cols-1"
          }`}
        >
          {lessonTypes.length > 0 && (
            <div className="min-w-0">
              <FieldLabel className="!mb-1">Loại tiết</FieldLabel>
              <SegmentedButtons
                compact
                disabled={disabled}
                options={lessonTypes.map((item) => ({ value: item.id, label: item.label }))}
                value={activeLessonType?.id ?? values.lessonTypeId}
                onSelect={(nextId) => onChange(applyLessonTypeChange(values, nextId, pack))}
              />
            </div>
          )}
          <div className="min-w-0">
            <FieldLabel className="!mb-1">Sức học của lớp</FieldLabel>
            <SegmentedButtons
              compact
              disabled={disabled}
              options={ABILITY_LEVELS}
              value={values.abilityLevel}
              onSelect={(abilityLevel) => set({ abilityLevel })}
            />
          </div>
        </div>

        {activeLessonType && minutesMap && (
          <div>
            <FieldLabel className="!mb-1">Chia thời gian</FieldLabel>
            <div className="grid grid-cols-2 gap-1.5 sm:flex">
              {activeLessonType.activities.map((activity) => {
                const minutes = minutesMap[activity.id] ?? 0;
                const canMinus =
                  !disabled && canAdjustActivity(activeLessonType, minutesMap, activity.id, -1);
                const canPlus =
                  !disabled && canAdjustActivity(activeLessonType, minutesMap, activity.id, 1);
                return (
                  <div
                    key={activity.id}
                    title={activity.label}
                    style={{ flex: `${Math.max(minutes, 1)} 1 0` }}
                    className={`min-w-0 rounded-lg px-1.5 py-1.5 text-center sm:min-w-28 ${ACTIVITY_TINT[activity.role]}`}
                  >
                    <div className="truncate text-xs font-medium text-fg">{activity.label}</div>
                    <div className="mt-1 flex items-center justify-center gap-1">
                      <button
                        type="button"
                        aria-label={`Bớt ${activity.label}`}
                        disabled={!canMinus}
                        onClick={() =>
                          onChange(applyActivityMinuteStep(values, activity.id, -1, pack))
                        }
                        className="flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded-md border border-border-strong bg-surface text-xs font-semibold text-fg hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-35"
                      >
                        −
                      </button>
                      <span className="min-w-11 text-xs font-semibold whitespace-nowrap text-fg">
                        {minutes} phút
                      </span>
                      <button
                        type="button"
                        aria-label={`Thêm ${activity.label}`}
                        disabled={!canPlus}
                        onClick={() =>
                          onChange(applyActivityMinuteStep(values, activity.id, 1, pack))
                        }
                        className="flex h-6 w-6 shrink-0 cursor-pointer items-center justify-center rounded-md border border-border-strong bg-surface text-xs font-semibold text-fg hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-35"
                      >
                        +
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {pack && visibleOptions.length > 0 && (
          <div className="flex flex-col gap-2.5 sm:flex-row">
            {visibleOptions.map((option) => (
              <PackOptionControl
                key={option.id}
                option={option}
                values={values}
                pack={pack}
                disabled={disabled}
                onChange={onChange}
              />
            ))}
          </div>
        )}

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <div>
            <FieldLabel htmlFor="objectives" className="!mb-1">
              Yêu cầu cần đạt
            </FieldLabel>
            <Textarea
              id="objectives"
              rows={3}
              value={values.objectives}
              disabled={disabled}
              onChange={(e) => set({ objectives: e.target.value })}
              placeholder="Mỗi dòng một ý"
              className="resize-none !py-1.5"
            />
          </div>
          <div>
            <FieldLabel htmlFor="teaching-goals" className="!mb-1">
              Dặn thêm cho AI
            </FieldLabel>
            <Textarea
              id="teaching-goals"
              rows={3}
              maxLength={2000}
              value={values.teachingGoals}
              disabled={disabled}
              onChange={(e) => set({ teachingGoals: e.target.value })}
              placeholder="Ví dụ: lấy ví dụ gần với đời sống"
              className="resize-none !py-1.5"
            />
          </div>
        </div>
      </section>

      <section className="flex flex-col gap-2.5 border-t border-border pt-3">
        <h3 className="text-sm font-semibold text-fg">Slide</h3>

        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-[1.8fr_0.9fr_1fr]">
          <div className="col-span-2 sm:col-span-1">
            <FieldLabel className="!mb-1">Độ chi tiết</FieldLabel>
            <SegmentedButtons
              compact
              disabled={disabled}
              options={DETAIL_LEVELS}
              value={slide.detail_level}
              onSelect={(detail_level) => setSlide({ detail_level })}
            />
          </div>
          <div>
            <FieldLabel htmlFor="slide-count" className="!mb-1">
              Số slide
            </FieldLabel>
            <Input
              id="slide-count"
              type="number"
              min={1}
              max={60}
              placeholder="Tự động"
              disabled={disabled}
              value={slide.target_slide_count ?? ""}
              onChange={(e) =>
                setSlide({ target_slide_count: e.target.value ? Number(e.target.value) : null })
              }
              className="!py-1.5"
            />
          </div>
          <div>
            <FieldLabel className="!mb-1">Hình minh họa</FieldLabel>
            <SegmentedButtons
              compact
              disabled={disabled}
              options={[
                { value: true, label: "Có" },
                { value: false, label: "Không" },
              ]}
              value={values.includeImages}
              onSelect={(includeImages) => set({ includeImages })}
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <div>
            <FieldLabel className="!mb-1">Ngôn ngữ</FieldLabel>
            <SegmentedButtons
              compact
              disabled={disabled}
              options={LANGUAGES}
              value={values.language}
              onSelect={(language) => set({ language })}
            />
          </div>
          <div>
            <FieldLabel className="!mb-1">
              Màu: <span className="font-normal text-fg-muted">{activeThemeLabel}</span>
            </FieldLabel>
            <div className="flex gap-1.5">
              <button
                type="button"
                disabled={disabled}
                aria-pressed={slide.theme_name === null}
                aria-label="Theo môn"
                title="Theo môn"
                onClick={() => setSlide({ theme_name: null })}
                style={{
                  background: `linear-gradient(120deg, ${SLIDE_THEME_PRESETS.modern_light.background_color} 50%, ${SLIDE_THEME_PRESETS.stem_blueprint.background_color} 50%)`,
                }}
                className={`grid h-8 flex-1 cursor-pointer place-items-center rounded-lg border border-border-strong disabled:cursor-not-allowed disabled:opacity-50 ${
                  slide.theme_name === null ? "ring-2 ring-brand-text ring-offset-1" : ""
                }`}
              >
                <span className="h-1.5 w-1/2 rounded-full bg-accent" />
              </button>
              {SLIDE_THEME_LIST.map((theme) => {
                const active = slide.theme_name === theme.name;
                return (
                  <button
                    key={theme.name}
                    type="button"
                    disabled={disabled}
                    aria-pressed={active}
                    aria-label={theme.label}
                    title={theme.label}
                    onClick={() => setSlide({ theme_name: theme.name as SlideThemeName })}
                    style={{ backgroundColor: theme.background_color }}
                    className={`grid h-8 flex-1 cursor-pointer place-items-center rounded-lg border border-border-strong disabled:cursor-not-allowed disabled:opacity-50 ${
                      active ? "ring-2 ring-brand-text ring-offset-1" : ""
                    }`}
                  >
                    <span
                      className="h-1.5 w-1/2 rounded-full"
                      style={{ backgroundColor: theme.primary_color }}
                    />
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
