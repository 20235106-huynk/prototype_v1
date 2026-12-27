"use client";

import React, { FormEvent, useEffect, useState } from "react";
import {
  SLIDE_LAYOUT_META,
  SLIDE_THEME_LIST,
  type SaveCustomPackPayload,
  type SlideLayout,
  type SlideThemeName,
  type SubjectPackInfo,
} from "@lecture/design-system";
import {
  createCustomPack,
  generatePackDraft,
  updateCustomPack,
} from "@/lib/api";
import {
  Alert,
  Badge,
  Button,
  CheckboxField,
  FieldLabel,
  Input,
  Select,
  Textarea,
} from "@/ui";

const EMPTY_DRAFT: SaveCustomPackPayload = {
  name: "",
  description: "",
  pedagogical_framework: "",
  competency_standards: [],
  slide_blueprint_rules: "",
  teacher_style_guidelines: "",
  preferred_layouts: ["title", "bullets", "image_split", "two_column", "summary"],
  critic_rubric: [],
  default_theme_name: "academic_dark",
  is_public: false,
};

/** Ba trường thiết kế chưa có ô chỉnh, phải mang theo để lưu gói không làm mất. */
function designFields(pack: SubjectPackInfo | SaveCustomPackPayload) {
  return {
    preferred_elements: pack.preferred_elements,
    visual_style_prompt: pack.visual_style_prompt,
    background_motif: pack.background_motif,
  };
}

export function PackBuilderModal({
  open,
  token,
  isAdmin,
  initialPack,
  onClose,
  onSaved,
}: {
  open: boolean;
  token: string;
  isAdmin: boolean;
  initialPack?: SubjectPackInfo | null;
  onClose: () => void;
  onSaved: (saved: SubjectPackInfo) => void;
}) {
  const [subjectPrompt, setSubjectPrompt] = useState("");
  const [audiencePrompt, setAudiencePrompt] = useState("Sinh viên đại học / Người tự học");
  const [notesPrompt, setNotesPrompt] = useState("");

  const [draft, setDraft] = useState<SaveCustomPackPayload>(EMPTY_DRAFT);
  const [hasDraft, setHasDraft] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const isEditing = Boolean(initialPack && initialPack.source === "custom");

  useEffect(() => {
    if (!open) return;
    setError("");
    if (initialPack && initialPack.source === "custom") {
      setSubjectPrompt(initialPack.name);
      setDraft({
        name: initialPack.name,
        description: initialPack.description || "",
        pedagogical_framework: initialPack.pedagogical_framework || "",
        competency_standards: initialPack.competency_standards || [],
        slide_blueprint_rules: initialPack.slide_blueprint_rules || "",
        teacher_style_guidelines: initialPack.teacher_style_guidelines || "",
        preferred_layouts:
          initialPack.preferred_layouts?.length > 0
            ? initialPack.preferred_layouts
            : ["title", "bullets", "summary"],
        critic_rubric: initialPack.critic_rubric || [],
        default_theme_name: initialPack.default_theme_name || "academic_dark",
        ...designFields(initialPack),
        is_public: Boolean(initialPack.is_public),
      });
      setHasDraft(true);
    } else {
      setSubjectPrompt("");
      setAudiencePrompt("Sinh viên đại học / Người tự học");
      setNotesPrompt("");
      setDraft(EMPTY_DRAFT);
      setHasDraft(false);
    }
  }, [open, initialPack]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  async function handleGenerateWithAI(e: FormEvent) {
    e.preventDefault();
    if (!subjectPrompt.trim()) return;
    setError("");
    setGenerating(true);
    try {
      const generated = await generatePackDraft(token, {
        subject_name: subjectPrompt.trim(),
        target_audience: audiencePrompt.trim() || "Sinh viên / Người tự học",
        teaching_notes: notesPrompt.trim(),
      });
      setDraft({
        ...generated,
        // TODO(PR-DS-09): AI chọn được ba trường này thì lấy theo bản nháp mới.
        ...designFields(draft),
        is_public: draft.is_public,
      });
      setHasDraft(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể nhờ AI tạo bản nháp môn học");
    } finally {
      setGenerating(false);
    }
  }

  function toggleLayout(layout: SlideLayout) {
    const exists = draft.preferred_layouts.includes(layout);
    if (exists && draft.preferred_layouts.length <= 1) return;
    const next = exists
      ? draft.preferred_layouts.filter((l) => l !== layout)
      : [...draft.preferred_layouts, layout];
    setDraft({ ...draft, preferred_layouts: next });
  }

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const payload: SaveCustomPackPayload = {
        ...draft,
        competency_standards: draft.competency_standards.filter((c) => c.trim()),
        critic_rubric: draft.critic_rubric.filter((r) => r.trim()),
      };
      const saved =
        isEditing && initialPack
          ? await updateCustomPack(token, initialPack.id, payload)
          : await createCustomPack(token, payload);
      onSaved(saved);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể lưu gói môn học");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="pack-builder-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
    >
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-border bg-surface shadow-floating">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-border bg-surface px-6 py-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 id="pack-builder-title" className="text-base font-semibold text-fg">
                {isEditing ? "Chỉnh sửa gói môn học" : "Thiết kế gói môn học mới cùng AI"}
              </h2>
                          </div>
            <p className="text-xs text-fg-muted">
              Mô tả ngắn môn dạy của bạn để AI gợi ý khung phương pháp, bố cục slide và tiêu chí kiểm tra nguồn
            </p>
          </div>
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Đóng
          </Button>
        </div>

        <div className="space-y-6 p-6">
          {/* Step A: Prompt self-hosted LLM */}
          <form
            onSubmit={handleGenerateWithAI}
            className="space-y-4 rounded-2xl border border-border bg-canvas-subtle p-4"
          >
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <FieldLabel htmlFor="pack-subject-name">Tên môn học / chuyên ngành</FieldLabel>
                <Input
                  id="pack-subject-name"
                  placeholder="VD: Dược lý học lâm sàng, Lịch sử lớp 12..."
                  value={subjectPrompt}
                  onChange={(e) => setSubjectPrompt(e.target.value)}
                  required
                />
              </div>
              <div>
                <FieldLabel htmlFor="pack-audience">Đối tượng người học</FieldLabel>
                <Input
                  id="pack-audience"
                  placeholder="VD: Sinh viên Y4, Học sinh THPT..."
                  value={audiencePrompt}
                  onChange={(e) => setAudiencePrompt(e.target.value)}
                />
              </div>
            </div>

            <div>
              <FieldLabel htmlFor="pack-notes" hint="Không bắt buộc">
                Bạn muốn bài giảng môn này dẫn dắt theo kiểu nào?
              </FieldLabel>
              <Textarea
                id="pack-notes"
                rows={2}
                placeholder="VD: Mở đầu bằng ca bệnh thực tế, phân tích cơ chế tác dụng, phác đồ điều trị và lưu ý chống chỉ định..."
                value={notesPrompt}
                onChange={(e) => setNotesPrompt(e.target.value)}
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-fg-muted">
                Bạn có thể chỉnh sửa lại mọi thông tin sau khi AI tạo bản nháp.
              </span>
              <Button
                type="submit"
                variant={hasDraft ? "secondary" : "primary"}
                size="sm"
                loading={generating}
                disabled={!subjectPrompt.trim()}
              >
                {generating
                  ? "Đang soạn khung môn học..."
                  : hasDraft
                    ? "Nhờ AI gợi ý lại"
                    : "Nhờ AI gợi ý khung môn học"}
              </Button>
            </div>
          </form>

          {error && <Alert variant="danger">{error}</Alert>}

          {/* Step B: Review & Save */}
          {hasDraft && (
            <form onSubmit={handleSave} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <FieldLabel>Tên hiển thị của gói môn học</FieldLabel>
                  <Input
                    value={draft.name}
                    onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                    required
                  />
                </div>
                <div>
                  <FieldLabel>Bảng màu slide mặc định</FieldLabel>
                  <Select
                    value={draft.default_theme_name}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        default_theme_name: e.target.value as SlideThemeName,
                      })
                    }
                  >
                    {SLIDE_THEME_LIST.map((t) => (
                      <option key={t.name} value={t.name}>
                        {t.label} — {t.description}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <FieldLabel>Khung phương pháp giảng dạy</FieldLabel>
                  <Input
                    value={draft.pedagogical_framework}
                    onChange={(e) =>
                      setDraft({ ...draft, pedagogical_framework: e.target.value })
                    }
                    required
                  />
                </div>
                <div>
                  <FieldLabel>Mô tả ngắn</FieldLabel>
                  <Input
                    value={draft.description}
                    onChange={(e) => setDraft({ ...draft, description: e.target.value })}
                  />
                </div>
              </div>

              <div>
                <FieldLabel>Các kiểu bố cục slide ưu tiên dùng</FieldLabel>
                <div className="flex flex-wrap gap-1.5">
                  {(Object.keys(SLIDE_LAYOUT_META) as SlideLayout[]).map((layoutKey) => {
                    const active = draft.preferred_layouts.includes(layoutKey);
                    return (
                      <button
                        key={layoutKey}
                        type="button"
                        onClick={() => toggleLayout(layoutKey)}
                        className={`cursor-pointer rounded-lg border px-2.5 py-1 text-xs transition-all ${
                          active
                            ? "border-brand bg-brand-subtle font-medium text-brand-text"
                            : "border-border bg-canvas-subtle text-fg-muted hover:text-fg"
                        }`}
                      >
                        {SLIDE_LAYOUT_META[layoutKey].label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <FieldLabel>Quy tắc chia mạch bài giảng</FieldLabel>
                <Textarea
                  rows={2}
                  value={draft.slide_blueprint_rules}
                  onChange={(e) =>
                    setDraft({ ...draft, slide_blueprint_rules: e.target.value })
                  }
                  required
                />
              </div>

              <div>
                <FieldLabel>Hướng dẫn giọng văn &amp; cách trình bày cho AI</FieldLabel>
                <Textarea
                  rows={2}
                  value={draft.teacher_style_guidelines}
                  onChange={(e) =>
                    setDraft({ ...draft, teacher_style_guidelines: e.target.value })
                  }
                  required
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <FieldLabel hint="Mỗi dòng 1 mục tiêu">Chuẩn đầu ra cần đạt</FieldLabel>
                  <Textarea
                    rows={3}
                    value={draft.competency_standards.join("\n")}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        competency_standards: e.target.value.split("\n"),
                      })
                    }
                    required
                  />
                </div>
                <div>
                  <FieldLabel hint="Mỗi dòng 1 tiêu chí">
                    Tiêu chí kiểm tra chéo &amp; chống bịa nguồn
                  </FieldLabel>
                  <Textarea
                    rows={3}
                    value={draft.critic_rubric.join("\n")}
                    onChange={(e) =>
                      setDraft({
                        ...draft,
                        critic_rubric: e.target.value.split("\n"),
                      })
                    }
                    required
                  />
                </div>
              </div>

              {isAdmin && (
                <CheckboxField
                  checked={Boolean(draft.is_public)}
                  onChange={(checked) => setDraft({ ...draft, is_public: checked })}
                  label="Chia sẻ gói môn học này cho tất cả người dùng trên hệ thống"
                />
              )}

              <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
                <Button type="button" variant="ghost" onClick={onClose}>
                  Hủy
                </Button>
                <Button type="submit" variant="success" loading={saving}>
                  {isEditing ? "Lưu cập nhật" : "Lưu gói môn học này"}
                </Button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
