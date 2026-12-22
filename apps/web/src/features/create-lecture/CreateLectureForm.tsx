"use client";

import React, { FormEvent, useState } from "react";
import {
  estimateLectureCredits,
  SLIDE_THEME_LIST,
  type LectureOutputMode,
  type RenderOptions,
  type SlideThemeName,
  type SubjectPackInfo,
} from "@lecture/design-system";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  CheckboxField,
  FieldLabel,
  Input,
  Select,
} from "@/ui";

const DEFAULT_PACKS: SubjectPackInfo[] = [
  {
    id: "general",
    name: "Tổng quát (Bloom's Taxonomy)",
    description: "Phù hợp cho bài đọc tổng hợp, báo cáo và giáo trình đại cương.",
    pedagogical_framework: "Bloom's Taxonomy",
    competency_standards: [],
    preferred_layouts: ["title", "bullets", "image_split", "two_column", "summary"],
    default_theme_name: "academic_dark",
  },
  {
    id: "stem_math_physics",
    name: "Toán – Lý – Hóa – Kỹ thuật (5E & Ví dụ mẫu)",
    description: "Dành cho tài liệu có định lý, phương trình LaTeX và bài giải mẫu.",
    pedagogical_framework: "Mô hình 5E + Ví dụ mẫu",
    competency_standards: [],
    preferred_layouts: ["title", "formula_walkthrough", "image_split", "two_column", "summary"],
    default_theme_name: "stem_blueprint",
  },
  {
    id: "computer_science",
    name: "CNTT & Lập trình (CDIO + Đọc hiểu code)",
    description: "Dành cho thuật toán, kiến trúc phần mềm và mã nguồn.",
    pedagogical_framework: "CDIO",
    competency_standards: [],
    preferred_layouts: ["title", "image_split", "code_walkthrough", "two_column", "summary"],
    default_theme_name: "academic_dark",
  },
  {
    id: "humanities_business",
    name: "Kinh tế – Xã hội – Quản trị (Tình huống)",
    description: "Dành cho phân tích tình huống, kinh tế, luật và quản trị.",
    pedagogical_framework: "Case-Based Learning",
    competency_standards: [],
    preferred_layouts: ["title", "bullets", "two_column", "image_split", "summary"],
    default_theme_name: "modern_light",
  },
  {
    id: "languages",
    name: "Ngoại ngữ (CEFR + Giao tiếp)",
    description: "Dành cho bài học từ vựng, ngữ pháp và hội thoại.",
    pedagogical_framework: "PPP & CEFR",
    competency_standards: [],
    preferred_layouts: ["title", "bullets", "two_column", "image_split", "summary"],
    default_theme_name: "minimal_slate",
  },
];

export interface CreateLectureValues {
  file: File;
  title: string;
  subjectPack: string;
  outputMode: LectureOutputMode;
  includeImages: boolean;
  voice: string;
  renderOptions: RenderOptions;
}

export function CreateLectureForm({
  packs,
  selectedPackId,
  onSelectedPackIdChange,
  onOpenPackBuilder,
  onDeleteCustomPack,
  outputMode,
  onOutputModeChange,
  voice,
  onVoiceChange,
  renderOptions,
  onRenderOptionsChange,
  busy,
  error,
  onSubmit,
}: {
  packs: SubjectPackInfo[];
  selectedPackId: string;
  onSelectedPackIdChange: (packId: string) => void;
  onOpenPackBuilder: (editPack?: SubjectPackInfo | null) => void;
  onDeleteCustomPack: (pack: SubjectPackInfo) => Promise<void>;
  outputMode: LectureOutputMode;
  onOutputModeChange: (mode: LectureOutputMode) => void;
  voice: string;
  onVoiceChange: (voice: string) => void;
  renderOptions: RenderOptions;
  onRenderOptionsChange: (next: RenderOptions) => void;
  busy: boolean;
  error: string;
  onSubmit: (values: CreateLectureValues) => Promise<void>;
}) {
  const availablePacks = packs.length > 0 ? packs : DEFAULT_PACKS;
  // TODO(PR-FE-10): Thêm lớp, thời lượng, yêu cầu cần đạt; bài nháp còn nguyên khi tải lại trang.
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [includeImages, setIncludeImages] = useState(true);
  const [showAdvanced, setShowAdvanced] = useState(false);

  const builtinPacks = availablePacks.filter((p) => p.source !== "custom");
  const customPacks = availablePacks.filter((p) => p.source === "custom");

  const selectedPack =
    availablePacks.find((p) => p.id === selectedPackId) || availablePacks[0];

  // TODO(PR-FE-10): Lấy chi phí từ /estimate, bỏ estimateLectureCredits.
  const estimatedCredits = estimateLectureCredits({
    outputMode,
    includeImages,
    targetSlideCount: renderOptions.slide.target_slide_count,
  });

  // TODO(PR-PIPE-02): Tài liệu đang "processing" thì hỏi lại mỗi 2 giây, chờ "ready" mới lên dàn
  //   ý.
  async function handleFormSubmit(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    await onSubmit({
      file,
      title,
      subjectPack: selectedPack.id,
      outputMode,
      includeImages,
      voice,
      renderOptions,
    });
  }

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Tạo bài giảng mới</CardTitle>
          <CardDescription>
            Chọn tài liệu và môn học là có thể tạo ngay; mở phần tùy chỉnh nếu muốn chọn màu slide hoặc giọng đọc riêng
          </CardDescription>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="brand">Dự kiến: {estimatedCredits} credits</Badge>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setShowAdvanced((v) => !v)}
          >
            {showAdvanced ? "Ẩn tùy chỉnh" : "Tùy chỉnh thêm"}
          </Button>
        </div>
      </CardHeader>

      <CardContent>
        <form onSubmit={handleFormSubmit} className="space-y-5">
          <div className="grid gap-4 md:grid-cols-3">
            {/* TODO(PR-FE-03): Thêm công tắc "Tải file mới" / "Chọn tài liệu đã có"; hiện tên, số
                trang, dung lượng, nhãn OCR, trạng thái. */}
            {/* TODO(PR-FE-10): Sau khi có tài liệu, hiện PageRangePicker và phần còn thiếu so với
                tiêu chuẩn môn. */}
            <div>
              <FieldLabel htmlFor="material-file" hint="PDF, DOCX, PPTX, Ảnh, MD">
                Tài liệu đầu vào
              </FieldLabel>
              <Input
                id="material-file"
                type="file"
                accept=".pdf,.docx,.pptx,.png,.jpg,.jpeg,.webp,.md,.txt"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                required
              />
            </div>

            <div>
              <div className="mb-1.5 flex items-baseline justify-between gap-2">
                <label
                  htmlFor="subject-pack"
                  className="block text-xs font-medium text-fg-secondary"
                >
                  Nhóm môn học
                </label>
                <button
                  type="button"
                  onClick={() => onOpenPackBuilder(null)}
                  className="cursor-pointer text-[11px] font-medium text-brand-text hover:underline"
                >
                  + Tạo môn mới bằng AI
                </button>
              </div>
              <Select
                id="subject-pack"
                value={selectedPack?.id || "general"}
                onChange={(e) => onSelectedPackIdChange(e.target.value)}
              >
                <optgroup label="Môn học có sẵn">
                  {builtinPacks.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </optgroup>
                {customPacks.length > 0 && (
                  <optgroup label="Gói môn học tự tạo">
                    {customPacks.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </optgroup>
                )}
              </Select>
              <div className="mt-1 flex items-center justify-between text-[11px] text-fg-muted">
                <span className="truncate">{selectedPack?.pedagogical_framework}</span>
                {selectedPack?.source === "custom" && selectedPack.is_owned && (
                  <span className="ml-2 flex shrink-0 items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onOpenPackBuilder(selectedPack)}
                      className="cursor-pointer text-brand-text hover:underline"
                    >
                      Sửa
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteCustomPack(selectedPack)}
                      className="cursor-pointer text-danger hover:underline"
                    >
                      Xóa
                    </button>
                  </span>
                )}
              </div>
            </div>

            {/* TODO(PR-FE-16): Thêm ô chọn chương trình và bài; chọn xong điền sẵn, vẫn cho nhập
                tay. */}
            <div>
              <FieldLabel htmlFor="lecture-title" hint="Không bắt buộc">
                Tên bài giảng
              </FieldLabel>
              <Input
                id="lecture-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Bỏ trống để lấy theo tên file"
              />
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-3">
            {/* TODO(PR-FE-10): Bỏ chọn kiểu xuất ở bước này; video làm sau khi đã có slide. */}
            <button
              type="button"
              onClick={() => onOutputModeChange("video")}
              className={`cursor-pointer rounded-xl border p-3.5 text-left transition-all ${
                outputMode === "video"
                  ? "border-brand bg-brand-subtle"
                  : "border-border bg-canvas-subtle hover:border-border-strong"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-fg">
                  Slide + Video bài giảng
                </span>
                <Badge variant={outputMode === "video" ? "brand" : "neutral"}>
                  MP4 + HTML5
                </Badge>
              </div>
              <p className="mt-1 text-xs text-fg-muted">
                Xuất cả bộ slide trình chiếu lẫn video có giọng đọc thuyết minh
              </p>
            </button>

            <button
              type="button"
              onClick={() => onOutputModeChange("slides")}
              className={`cursor-pointer rounded-xl border p-3.5 text-left transition-all ${
                outputMode === "slides"
                  ? "border-brand bg-brand-subtle"
                  : "border-border bg-canvas-subtle hover:border-border-strong"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-fg">
                  Chỉ tạo bộ Slide
                </span>
                <Badge variant={outputMode === "slides" ? "brand" : "neutral"}>
                  Nhanh hơn
                </Badge>
              </div>
              <p className="mt-1 text-xs text-fg-muted">
                Tạo bộ slide kèm phần ghi chú thuyết trình cho người đứng lớp
              </p>
            </button>

            <div className="flex items-center rounded-xl border border-border bg-canvas-subtle p-3.5">
              <CheckboxField
                checked={includeImages}
                onChange={setIncludeImages}
                label="Tạo thêm hình minh họa"
                description="Vẽ hình minh họa cho các slide trọng tâm"
              />
            </div>
          </div>

          {showAdvanced && (
            <div className="grid gap-5 rounded-2xl border border-border bg-canvas-subtle p-5 md:grid-cols-2">
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-brand-text">
                    Trình bày Slide
                  </h3>
                  <span className="text-[11px] text-fg-muted">
                    Mặc định môn: {selectedPack?.default_theme_name || "academic_dark"}
                  </span>
                </div>

                <div>
                  <FieldLabel>Bảng màu slide</FieldLabel>
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        onRenderOptionsChange({
                          ...renderOptions,
                          slide: { ...renderOptions.slide, theme_name: null },
                        })
                      }
                      className={`cursor-pointer rounded-xl border px-3 py-2 text-left text-xs transition-all ${
                        renderOptions.slide.theme_name === null
                          ? "border-brand bg-brand-subtle font-semibold text-fg"
                          : "border-border bg-surface text-fg-secondary"
                      }`}
                    >
                      Theo mặc định môn học
                    </button>
                    {SLIDE_THEME_LIST.map((preset) => {
                      const active = renderOptions.slide.theme_name === preset.name;
                      return (
                        <button
                          key={preset.name}
                          type="button"
                          onClick={() =>
                            onRenderOptionsChange({
                              ...renderOptions,
                              slide: {
                                ...renderOptions.slide,
                                theme_name: preset.name as SlideThemeName,
                              },
                            })
                          }
                          className={`flex cursor-pointer items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs transition-all ${
                            active
                              ? "border-brand bg-brand-subtle font-semibold text-fg"
                              : "border-border bg-surface text-fg-secondary"
                          }`}
                        >
                          <span
                            className="inline-block h-4 w-4 shrink-0 rounded-full border border-black/20"
                            style={{
                              background: `linear-gradient(135deg, ${preset.background_color} 50%, ${preset.primary_color} 50%)`,
                            }}
                          />
                          <span className="truncate">{preset.label}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <FieldLabel htmlFor="target-slides">
                      Số lượng: khoảng {renderOptions.slide.target_slide_count} slide
                    </FieldLabel>
                    <input
                      id="target-slides"
                      type="range"
                      min={4}
                      max={20}
                      value={renderOptions.slide.target_slide_count}
                      onChange={(e) =>
                        onRenderOptionsChange({
                          ...renderOptions,
                          slide: {
                            ...renderOptions.slide,
                            target_slide_count: Number(e.target.value),
                          },
                        })
                      }
                      className="mt-2 w-full accent-[var(--ds-brand)]"
                    />
                  </div>
                  <div>
                    <FieldLabel htmlFor="detail-level">Mức độ chi tiết</FieldLabel>
                    <Select
                      id="detail-level"
                      value={renderOptions.slide.detail_level}
                      onChange={(e) =>
                        onRenderOptionsChange({
                          ...renderOptions,
                          slide: {
                            ...renderOptions.slide,
                            detail_level: e.target.value as RenderOptions["slide"]["detail_level"],
                          },
                        })
                      }
                    >
                      <option value="concise">Ngắn gọn (Ôn nhanh)</option>
                      <option value="balanced">Vừa phải (Giảng chuẩn)</option>
                      <option value="detailed">Chi tiết</option>
                    </Select>
                  </div>
                </div>

                <CheckboxField
                  checked={renderOptions.slide.show_citations}
                  onChange={(checked) =>
                    onRenderOptionsChange({
                      ...renderOptions,
                      slide: { ...renderOptions.slide, show_citations: checked },
                    })
                  }
                  label="In vị trí trang tài liệu gốc ở chân mỗi slide"
                />
              </div>

              <div className="space-y-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-accent-text">
                  Video &amp; Giọng đọc
                </h3>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <FieldLabel htmlFor="tts-voice">Giọng đọc</FieldLabel>
                    <Select
                      id="tts-voice"
                      value={voice}
                      onChange={(e) => onVoiceChange(e.target.value)}
                    >
                      <option value="vi-female-1">Nữ miền Bắc</option>
                      <option value="vi-male-1">Nam trầm</option>
                      <option value="vi-female-2">Nữ miền Nam</option>
                      <option value="en-female-1">Tiếng Anh (Nữ)</option>
                    </Select>
                  </div>

                  <div>
                    <FieldLabel htmlFor="speech-rate">
                      Tốc độ đọc: {renderOptions.video.speech_rate.toFixed(2)}x
                    </FieldLabel>
                    <input
                      id="speech-rate"
                      type="range"
                      min={0.8}
                      max={1.3}
                      step={0.05}
                      value={renderOptions.video.speech_rate}
                      onChange={(e) =>
                        onRenderOptionsChange({
                          ...renderOptions,
                          video: {
                            ...renderOptions.video,
                            speech_rate: Number(e.target.value),
                          },
                        })
                      }
                      className="mt-2 w-full accent-[var(--ds-accent)]"
                    />
                  </div>

                  <div>
                    <FieldLabel htmlFor="video-res">Chất lượng hình ảnh</FieldLabel>
                    <Select
                      id="video-res"
                      value={renderOptions.video.resolution}
                      onChange={(e) =>
                        onRenderOptionsChange({
                          ...renderOptions,
                          video: {
                            ...renderOptions.video,
                            resolution: e.target.value as "720p" | "1080p",
                          },
                        })
                      }
                    >
                      <option value="1080p">Full HD 1080p</option>
                      <option value="720p">HD 720p (Xuất nhanh hơn)</option>
                    </Select>
                  </div>

                  <div>
                    <FieldLabel htmlFor="anim-style">Hiệu ứng chuyển cảnh</FieldLabel>
                    <Select
                      id="anim-style"
                      value={renderOptions.video.animation_style}
                      onChange={(e) =>
                        onRenderOptionsChange({
                          ...renderOptions,
                          video: {
                            ...renderOptions.video,
                            animation_style: e.target.value as "smooth" | "minimal" | "none",
                          },
                        })
                      }
                    >
                      <option value="smooth">Chuyển động mượt</option>
                      <option value="minimal">Hiện mờ nhẹ</option>
                      <option value="none">Không hiệu ứng</option>
                    </Select>
                  </div>
                </div>

                <CheckboxField
                  checked={renderOptions.video.include_subtitles}
                  onChange={(checked) =>
                    onRenderOptionsChange({
                      ...renderOptions,
                      video: { ...renderOptions.video, include_subtitles: checked },
                    })
                  }
                  label="Hiển thị phụ đề lời giảng trên video"
                />
              </div>
            </div>
          )}

          {error && <Alert variant="danger">{error}</Alert>}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <span className="text-xs text-fg-muted">
              Nếu quá trình xử lý gặp lỗi kỹ thuật, số credit đã trừ sẽ tự động hoàn lại vào tài khoản.
            </span>
            {/* TODO(PR-FE-10): Thêm nút "Tạo nhanh" có hộp xác nhận chi phí. */}
            <Button type="submit" size="lg" loading={busy} disabled={!file}>
              {busy ? "Đang xử lý..." : "Bắt đầu tạo bài giảng"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
