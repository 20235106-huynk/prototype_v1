"use client";

import React, { useState } from "react";
import {
  BLOOM_LEVEL_META,
  ResponsiveSlideViewport,
  resolveSlideTheme,
  SLIDE_LAYOUT_META,
  SLIDE_THEME_LIST,
  type BloomLevel,
  type LectureJob,
  type LectureOutputMode,
  type RenderOptions,
  type SlideDeckSpec,
  type SlideLayout,
  type SlideSpec,
  type SlideThemeName,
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
  FieldLabel,
  Input,
  Select,
  Tabs,
  Textarea,
} from "@/ui";

type ViewTab = "editor" | "video" | "slides";

export function SlideStudio({
  job,
  editableDeck,
  onDeckChange,
  outputMode,
  renderOptions,
  onRenderOptionsChange,
  busy,
  onRerender,
}: {
  job: LectureJob;
  editableDeck: SlideDeckSpec;
  onDeckChange: (next: SlideDeckSpec) => void;
  outputMode: LectureOutputMode;
  renderOptions: RenderOptions;
  onRenderOptionsChange: (next: RenderOptions) => void;
  busy: boolean;
  onRerender: () => Promise<void>;
}) {
  const [activeTab, setActiveTab] = useState<ViewTab>(
    job.video_url ? "video" : "editor"
  );
  const [selectedIdx, setSelectedIdx] = useState(0);

  const slides = editableDeck.slides;
  const safeIdx = Math.min(selectedIdx, Math.max(0, slides.length - 1));
  const activeSlide = slides[safeIdx];

  const isUpgradingToVideo =
    job.output_mode === "slides" && outputMode === "video";

  // TODO(PR-FE-12): Tự lưu sau khi ngừng gõ; gặp 409 thì mời tải bản mới, không làm mất chữ đang
  //   gõ.
  // TODO(PR-FE-12): Khóa ô sửa khi AI đang ghi nội dung và nói rõ lý do; lúc dựng video vẫn sửa
  //   được.
  function updateSlide(patch: Partial<SlideSpec>) {
    const nextSlides = slides.map((s, idx) =>
      idx === safeIdx ? { ...s, ...patch } : s
    );
    onDeckChange({ ...editableDeck, slides: nextSlides });
  }

  function handleThemeSwitch(themeName: SlideThemeName) {
    const preset = resolveSlideTheme(themeName);
    onDeckChange({ ...editableDeck, theme: preset });
    onRenderOptionsChange({
      ...renderOptions,
      slide: { ...renderOptions.slide, theme_name: themeName },
    });
  }

  if (!activeSlide) return null;

  return (
    <Card>
      <CardHeader>
        <div>
          <div className="flex items-center gap-2">
            <CardTitle>Kết quả &amp; Chỉnh sửa Slide</CardTitle>
            <Badge variant="success">Đã xong</Badge>
          </div>
          <CardDescription>
            Xem bài giảng đã xuất hoặc sửa trực tiếp nội dung từng slide rồi bấm cập nhật lại
          </CardDescription>
        </div>

        <Tabs<ViewTab>
          value={activeTab}
          onChange={setActiveTab}
          options={[
            {
              id: "editor",
              label: "Sửa từng Slide",
              badge: slides.length,
            },
            {
              id: "video",
              label: "Video MP4",
              disabled: !job.video_url,
            },
            {
              id: "slides",
              label: "Trình chiếu HTML5",
              disabled: !job.slide_html_url,
            },
          ]}
        />
      </CardHeader>

      <CardContent className="space-y-5">
        {activeTab === "editor" && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-canvas-subtle p-3">
              {/* TODO(PR-FE-06): Thêm nút thêm, nhân bản, chuyển trái/phải, xóa (khóa khi còn 1
                  slide); đánh lại slide_number, giữ slide_id (slide mới để trống), chuyển
                  selectedIdx theo. */}
              <div className="flex flex-wrap items-center gap-1.5">
                {slides.map((s, idx) => {
                  const selected = idx === safeIdx;
                  const meta = SLIDE_LAYOUT_META[s.layout];
                  return (
                    <button
                      key={s.slide_number}
                      type="button"
                      onClick={() => setSelectedIdx(idx)}
                      className={`cursor-pointer rounded-lg px-3 py-1.5 text-xs font-medium transition-all ${
                        selected
                          ? "bg-brand text-fg-on-brand shadow-sm"
                          : "border border-border bg-surface text-fg-secondary hover:border-border-strong"
                      }`}
                    >
                      Slide {s.slide_number}{" "}
                      <span className="opacity-75">· {meta?.badge || s.layout}</span>
                    </button>
                  );
                })}
              </div>

              <div className="flex items-center gap-2">
                <Select
                  aria-label="Chọn bảng màu"
                  value={editableDeck.theme.name}
                  onChange={(e) => handleThemeSwitch(e.target.value as SlideThemeName)}
                  className="w-44 py-1.5 text-xs"
                >
                  {SLIDE_THEME_LIST.map((t) => (
                    <option key={t.name} value={t.name}>
                      Màu: {t.label}
                    </option>
                  ))}
                </Select>

                {/* TODO(PR-FE-07): Thêm nút "Tải PowerPoint (.pptx)", tải xong thì
                    revokeObjectURL. */}
                {/* TODO(PR-FE-12): Bỏ nút lưu kèm xuất lại; thêm "Khôi phục bản trước" khi có bản
                    trước. */}
                <Button
                  type="button"
                  variant="success"
                  size="sm"
                  loading={busy}
                  onClick={onRerender}
                >
                  {busy
                    ? "Đang cập nhật..."
                    : isUpgradingToVideo
                      ? "Lưu & Xuất thêm Video (+15 credits)"
                      : "Lưu & Cập nhật bản xuất"}
                </Button>
              </div>
            </div>

            {isUpgradingToVideo && (
              <Alert variant="warning" title="Chuyển từ bản Slide sang Video">
                Bài giảng này ban đầu chỉ tạo Slide. Khi chuyển sang xuất Video, hệ thống sẽ trừ
                phần chênh lệch (+15 credits) để đọc lời giảng và ghép file MP4.
              </Alert>
            )}

            <div className="grid gap-6 lg:grid-cols-12">
              <div className="space-y-3 lg:col-span-7">
                <div className="flex items-center justify-between text-xs text-fg-muted">
                  <span className="font-medium text-fg-secondary">
                    Khung xem trước (tỉ lệ 16:9)
                  </span>
                  <span>
                    {SLIDE_LAYOUT_META[activeSlide.layout]?.label || activeSlide.layout}
                  </span>
                </div>

                {/* TODO(PR-FE-04): Truyền renderFormulaHtml dùng KaTeX (displayMode, throwOnError:
                    false). */}
                <ResponsiveSlideViewport
                  slide={activeSlide}
                  deck={editableDeck}
                  totalSlides={slides.length}
                  showCitations={renderOptions.slide.show_citations}
                  subtitleText={
                    renderOptions.video.include_subtitles && outputMode === "video"
                      ? activeSlide.narration_script.slice(0, 95) +
                        (activeSlide.narration_script.length > 95 ? "..." : "")
                      : null
                  }
                  className="border border-border shadow-elevated"
                />

                {/* TODO(PR-FE-07): Thêm khu "Hình minh họa": "Tạo bằng AI" (2 credits, sửa gợi ý,
                    chọn nhiều khung, không bấm đúp) và "Thêm hình của tôi"; xong thì cập nhật
                    slide và số dư credit. */}
                {/* TODO(PR-LIB-06): Thêm nút mở ElementLibraryModal để chọn hình có sẵn của môn.
                    */}
                {activeSlide.audio_url && (
                  <div className="rounded-xl border border-border bg-canvas-subtle p-3">
                    <div className="mb-1.5 flex items-center justify-between text-xs text-fg-muted">
                      <span>Bản thu giọng đọc hiện tại của Slide {activeSlide.slide_number}</span>
                      <span>~{activeSlide.estimated_duration_sec} giây</span>
                    </div>
                    <audio src={activeSlide.audio_url} controls className="h-8 w-full" />
                  </div>
                )}
              </div>

              {/* TODO(PR-FE-12): Hiện GroundingPanel của slide đang chọn và nút "AI soạn lại slide
                  này" kèm số credit. */}
              <div className="space-y-3.5 rounded-2xl border border-border bg-canvas-subtle p-4 lg:col-span-5">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <FieldLabel>Kiểu bố cục</FieldLabel>
                    <Select
                      value={activeSlide.layout}
                      onChange={(e) =>
                        updateSlide({ layout: e.target.value as SlideLayout })
                      }
                    >
                      {Object.entries(SLIDE_LAYOUT_META).map(([key, meta]) => (
                        <option key={key} value={key}>
                          {meta.label}
                        </option>
                      ))}
                    </Select>
                  </div>

                  <div>
                    <FieldLabel>Mức nhận thức Bloom</FieldLabel>
                    <Select
                      value={activeSlide.bloom_level || "understand"}
                      onChange={(e) =>
                        updateSlide({ bloom_level: e.target.value as BloomLevel })
                      }
                    >
                      {Object.entries(BLOOM_LEVEL_META).map(([key, meta]) => (
                        <option key={key} value={key}>
                          {meta.label}
                        </option>
                      ))}
                    </Select>
                  </div>
                </div>

                <div>
                  <FieldLabel>Tiêu đề</FieldLabel>
                  <Input
                    value={activeSlide.title}
                    onChange={(e) => updateSlide({ title: e.target.value })}
                  />
                </div>

                <div>
                  <FieldLabel hint="Tùy chọn">Dòng mô tả phụ</FieldLabel>
                  <Input
                    value={activeSlide.subtitle || ""}
                    onChange={(e) =>
                      updateSlide({ subtitle: e.target.value || null })
                    }
                  />
                </div>

                {activeSlide.layout === "two_column" ? (
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <FieldLabel>Cột trái (mỗi dòng 1 ý)</FieldLabel>
                      <Textarea
                        rows={4}
                        value={(activeSlide.left_column || []).join("\n")}
                        onChange={(e) =>
                          updateSlide({
                            left_column: e.target.value
                              .split("\n")
                              .filter((l) => l.trim()),
                          })
                        }
                      />
                    </div>
                    <div>
                      <FieldLabel>Cột phải (mỗi dòng 1 ý)</FieldLabel>
                      <Textarea
                        rows={4}
                        value={(activeSlide.right_column || []).join("\n")}
                        onChange={(e) =>
                          updateSlide({
                            right_column: e.target.value
                              .split("\n")
                              .filter((l) => l.trim()),
                          })
                        }
                      />
                    </div>
                  </div>
                ) : (
                  <div>
                    <FieldLabel>Các ý trên slide (mỗi dòng 1 ý)</FieldLabel>
                    <Textarea
                      rows={3}
                      value={(activeSlide.bullets || []).join("\n")}
                      onChange={(e) =>
                        updateSlide({
                          bullets: e.target.value.split("\n").filter((l) => l.trim()),
                        })
                      }
                    />
                  </div>
                )}

                {(activeSlide.layout === "formula_walkthrough" ||
                  activeSlide.formula_latex) && (
                  <div>
                    <FieldLabel hint="Cú pháp LaTeX">Công thức toán</FieldLabel>
                    <Input
                      value={activeSlide.formula_latex || ""}
                      onChange={(e) =>
                        updateSlide({ formula_latex: e.target.value || null })
                      }
                      // TODO(PR-FE-04): Cảnh báo dưới ô này khi ngoặc { } chưa đóng đủ.
                      placeholder="\mathcal{L}(\theta) = ..."
                    />
                  </div>
                )}

                {(activeSlide.layout === "code_walkthrough" ||
                  activeSlide.code_block) && (
                  <div>
                    <FieldLabel hint={activeSlide.code_language || "code"}>
                      Đoạn mã minh họa
                    </FieldLabel>
                    <Textarea
                      rows={3}
                      className="font-mono text-xs"
                      value={activeSlide.code_block || ""}
                      onChange={(e) =>
                        updateSlide({ code_block: e.target.value || null })
                      }
                    />
                  </div>
                )}

                {/* TODO(PR-DS-09): Thêm khung sửa chữ cho activeSlide.elements, có nút thêm/xóa
                    khối mẫu. */}
                <div>
                  <FieldLabel hint="Hiển thị cuối slide">Dòng ghi chú đóng khung</FieldLabel>
                  <Input
                    value={activeSlide.callout || ""}
                    onChange={(e) =>
                      updateSlide({ callout: e.target.value || null })
                    }
                  />
                </div>

                <div>
                  <FieldLabel hint="Chỉ hiện ở chế độ trình chiếu">
                    Ghi chú cho người dạy
                  </FieldLabel>
                  <Textarea
                    rows={2}
                    value={activeSlide.speaker_notes || ""}
                    onChange={(e) => updateSlide({ speaker_notes: e.target.value })}
                  />
                </div>

                {/* TODO(PR-FE-14): Chuyển việc sửa lời đọc sang NarrationReview ở nhánh video. */}
                <div>
                  <FieldLabel hint="Dùng để đọc thành tiếng trong video">
                    Lời thuyết minh (TTS)
                  </FieldLabel>
                  <Textarea
                    rows={3}
                    value={activeSlide.narration_script}
                    onChange={(e) =>
                      updateSlide({ narration_script: e.target.value })
                    }
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === "video" && job.video_url && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs text-fg-muted">
                Chất lượng: {renderOptions.video.resolution} · Giọng đọc: {job.voice}
              </span>
              <a
                href={job.video_url}
                target="_blank"
                rel="noreferrer"
                className="text-xs font-medium text-brand-text hover:underline"
              >
                Mở hoặc tải file MP4 ↗
              </a>
            </div>
            <video
              src={job.video_url}
              controls
              className="mx-auto aspect-video w-full max-w-4xl rounded-2xl border border-border bg-black shadow-elevated"
            />
          </div>
        )}

        {activeTab === "slides" && job.slide_html_url && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs text-fg-muted">
                Dùng phím mũi tên ← / → để chuyển trang
              </span>
              <a
                href={job.slide_html_url}
                target="_blank"
                rel="noreferrer"
                className="text-xs font-medium text-brand-text hover:underline"
              >
                Mở toàn màn hình ↗
              </a>
            </div>
            <iframe
              src={job.slide_html_url}
              title={job.title}
              className="h-[580px] w-full rounded-2xl border border-border bg-slate-950 shadow-elevated"
            />
          </div>
        )}
      </CardContent>
    </Card>
  );
}
