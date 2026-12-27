import React, { useEffect, useRef, useState } from "react";
import type { SlideDeckSpec, SlideSpec } from "../types/slide";
import { BLOOM_LEVEL_META, resolveSlideTheme } from "../tokens/slide-themes";

/** Chiều cao vùng an toàn ở đáy khung (theo hệ chuẩn 1920×1080) khi bật phụ đề video. */
export const SUBTITLE_SAFE_ZONE_PX = 112;
export const SUBTITLE_BOTTOM_OFFSET_PX = 102;

export interface TitleTypography {
  /** Cỡ chữ chuẩn ở 1920×1080 (bọc qua `px(...)` khi render). */
  fontSize: number;
  lineHeight: number;
  maxLines: number;
}

export interface CodeTypography {
  fontSize: number;
  lineHeight: number;
  padding: number;
  headerPaddingY: number;
  marginBottom: number;
}

export interface BulletsTypography {
  fontSize: number;
  lineHeight: number;
  itemMarginBottom: number;
  gap: number;
  summaryPaddingY: number;
  summaryPaddingX: number;
}

export interface TwoColumnTypography {
  fontSize: number;
  lineHeight: number;
  itemMarginBottom: number;
  padding: number;
  gap: number;
}

/**
 * Thang cỡ chữ tất định theo độ dài chuỗi/số dòng cho tiêu đề (52 → 44 → 38px),
 * giới hạn tối đa 2 dòng để chống tràn khung 16:9.
 */
export function resolveTitleTypography(
  title: string,
  isTitleSlide: boolean
): TitleTypography {
  const trimmed = title.trim();
  const len = trimmed.length;
  const explicitLines = trimmed ? trimmed.split(/\r?\n/).length : 1;

  if (isTitleSlide) {
    if (len > 85 || explicitLines >= 3) {
      return { fontSize: 50, lineHeight: 1.18, maxLines: 2 };
    }
    if (len > 52 || explicitLines === 2) {
      return { fontSize: 58, lineHeight: 1.18, maxLines: 2 };
    }
    return { fontSize: 68, lineHeight: 1.16, maxLines: 2 };
  }

  if (len > 85 || explicitLines >= 3) {
    return { fontSize: 38, lineHeight: 1.2, maxLines: 2 };
  }
  if (len > 55 || explicitLines === 2) {
    return { fontSize: 44, lineHeight: 1.18, maxLines: 2 };
  }
  return { fontSize: 52, lineHeight: 1.18, maxLines: 2 };
}

/** Tự động hạ cỡ chữ, khoảng cách dòng và padding hộp code khi vượt quá 10 dòng. */
export function resolveCodeTypography(code: string): CodeTypography {
  const lineCount = code.replace(/\r\n/g, "\n").trimEnd().split("\n").length;
  if (lineCount > 18) {
    return { fontSize: 14, lineHeight: 1.22, padding: 12, headerPaddingY: 6, marginBottom: 14 };
  }
  if (lineCount > 14) {
    return { fontSize: 16, lineHeight: 1.28, padding: 14, headerPaddingY: 6, marginBottom: 16 };
  }
  if (lineCount > 10) {
    return { fontSize: 19, lineHeight: 1.36, padding: 18, headerPaddingY: 7, marginBottom: 18 };
  }
  return { fontSize: 23, lineHeight: 1.48, padding: 24, headerPaddingY: 8, marginBottom: 24 };
}

/** Tự động hạ cỡ chữ và khoảng cách giữa các ý khi danh sách bullets có từ 6 ý trở lên. */
export function resolveBulletsTypography(bulletCount: number): BulletsTypography {
  if (bulletCount >= 8) {
    return {
      fontSize: 21,
      lineHeight: 1.3,
      itemMarginBottom: 8,
      gap: 10,
      summaryPaddingY: 8,
      summaryPaddingX: 16,
    };
  }
  if (bulletCount >= 6) {
    return {
      fontSize: 24,
      lineHeight: 1.38,
      itemMarginBottom: 10,
      gap: 12,
      summaryPaddingY: 10,
      summaryPaddingX: 18,
    };
  }
  return {
    fontSize: 29,
    lineHeight: 1.52,
    itemMarginBottom: 16,
    gap: 14,
    summaryPaddingY: 14,
    summaryPaddingX: 22,
  };
}

/** Hạ cỡ chữ cho bố cục 2 cột khi có cột chứa từ 6 ý trở lên. */
export function resolveTwoColumnTypography(maxColumnItems: number): TwoColumnTypography {
  if (maxColumnItems >= 8) {
    return { fontSize: 20, lineHeight: 1.3, itemMarginBottom: 8, padding: 22, gap: 10 };
  }
  if (maxColumnItems >= 6) {
    return { fontSize: 22, lineHeight: 1.38, itemMarginBottom: 11, padding: 26, gap: 10 };
  }
  return { fontSize: 27, lineHeight: 1.55, itemMarginBottom: 18, padding: 36, gap: 12 };
}

// TODO(PR-DS-08): Thêm progressRatio và getStepProgress(step, total), mặc định 1 khi xem trên web.
export interface SlideMotionState {
  headerOpacity?: number;
  headerTranslateY?: number;
  contentOpacity?: number;
  getItemOpacity?: (index: number) => number;
}

// TODO(PR-DS-03): Cho prop deck nhận thêm background_motif.
export interface SlideCanvasProps {
  slide: SlideSpec;
  deck: Pick<
    SlideDeckSpec,
    "deck_title" | "pedagogical_framework" | "theme"
  >;
  totalSlides: number;
  /** Logical canvas width (default 1920). Use 1280 for 720p renders. */
  width?: number;
  /** Logical canvas height (default 1080). Use 720 for 720p renders. */
  height?: number;
  showCitations?: boolean;
  /** Chỉ màn soạn bật: trình chiếu và video không được lộ khung trống cho học sinh. */
  showImagePlaceholder?: boolean;
  subtitleText?: string | null;
  motion?: SlideMotionState;
  renderImage?: (
    src: string,
    alt: string,
    style: React.CSSProperties
  ) => React.ReactNode;
  renderFormulaHtml?: (latex: string) => string | null;
}

export function SlideCanvas({
  slide,
  deck,
  totalSlides,
  width = 1920,
  height = 1080,
  showCitations = true,
  showImagePlaceholder = false,
  subtitleText = null,
  motion,
  renderImage,
  renderFormulaHtml,
}: SlideCanvasProps) {
  const theme = resolveSlideTheme(deck.theme);
  const scale = width / 1920;
  const px = (val: number) => Math.round(val * scale);

  const headerOpacity = motion?.headerOpacity ?? 1;
  const headerY = motion?.headerTranslateY ?? 0;
  const contentOpacity = motion?.contentOpacity ?? 1;
  const getItemOpacity = motion?.getItemOpacity ?? (() => 1);

  const formulaHtml = slide.formula_latex && renderFormulaHtml
    ? renderFormulaHtml(slide.formula_latex)
    : null;

  const bloomLabel = slide.bloom_level
    ? BLOOM_LEVEL_META[slide.bloom_level]?.label ?? slide.bloom_level
    : null;

  const isTitleSlide = slide.layout === "title";
  const isVisualFocus = slide.layout === "visual_focus";
  const hasSubtitle = Boolean(subtitleText && subtitleText.trim());

  const titleTypo = resolveTitleTypography(slide.title, isTitleSlide);
  const codeTypo = slide.code_block ? resolveCodeTypography(slide.code_block) : null;
  const bulletsTypo = resolveBulletsTypography(slide.bullets.length);
  const twoColTypo = resolveTwoColumnTypography(
    Math.max(slide.left_column?.length ?? 0, slide.right_column?.length ?? 0)
  );

  // Bố cục chữ thường chỉ chờ hình khi bài soạn có gợi ý hình.
  const awaitsImage =
    showImagePlaceholder &&
    !slide.image_url &&
    (isVisualFocus ||
      slide.layout === "image_split" ||
      Boolean(slide.image_hint || slide.image_prompt));
  const hasImageSlot = Boolean(slide.image_url) || awaitsImage;
  // Không có hình thì thẻ là nội dung chính nên hiện đủ mọi ý, không cắt còn 3.
  const cards = hasImageSlot ? slide.bullets.slice(0, 3) : slide.bullets;
  const cardColumns = cards.length === 4 ? 2 : Math.min(3, cards.length);

  const imageElement = (maxH: number) => {
    if (!slide.image_url) {
      return (
        <div
          style={{
            width: "100%",
            maxWidth: px(900),
            height: "100%",
            maxHeight: px(maxH),
            boxSizing: "border-box",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            alignItems: "center",
            gap: px(14),
            padding: px(28),
            borderRadius: px(20),
            border: `${Math.max(2, px(3))}px dashed ${theme.muted_text_color}`,
            backgroundColor: "rgba(148,163,184,0.18)",
            color: theme.muted_text_color,
            textAlign: "center",
            overflow: "hidden",
          }}
        >
          <span style={{ fontSize: px(28), fontWeight: 700 }}>Chưa có hình</span>
          {slide.image_hint && (
            <span style={{ fontSize: px(23), lineHeight: 1.4 }}>{slide.image_hint}</span>
          )}
        </div>
      );
    }
    const imgStyle: React.CSSProperties = {
      maxWidth: "100%",
      maxHeight: px(maxH),
      objectFit: "contain",
      borderRadius: px(20),
      border: `${Math.max(2, px(3))}px solid ${theme.primary_color}`,
      boxShadow: `0 ${px(16)}px ${px(40)}px rgba(0,0,0,0.22)`,
    };
    if (renderImage) {
      return renderImage(slide.image_url, slide.title, imgStyle);
    }
    return <img src={slide.image_url} alt={slide.title} style={imgStyle} />;
  };

  return (
    <div
      style={{
        position: "relative",
        width,
        height,
        backgroundColor: theme.background_color,
        color: theme.text_color,
        fontFamily: theme.font_family,
        padding: `${px(60)}px ${px(80)}px ${px(48)}px`,
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        overflow: "hidden",
        boxSizing: "border-box",
      }}
    >
      {/* TODO(PR-DS-03): Đặt <SlideBackdropMotif> dưới lớp nội dung, pointerEvents: "none". */}
      {/* Top Brand Gradient Accent Bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: Math.max(6, px(10)),
          background: `linear-gradient(90deg, ${theme.primary_color}, ${theme.accent_color})`,
        }}
      />

      {/* Header Block */}
      <div
        style={{
          opacity: headerOpacity,
          transform: `translateY(${px(headerY)}px)`,
          textAlign: isTitleSlide ? "center" : "left",
          marginTop: isTitleSlide ? px(hasSubtitle ? 96 : 130) : 0,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: px(10),
            fontSize: px(18),
            fontWeight: 600,
            textTransform: "uppercase",
            letterSpacing: `${Number((1.8 * scale).toFixed(2))}px`,
            color: theme.accent_color,
            marginBottom: px(12),
          }}
        >
          <span>{deck.pedagogical_framework}</span>
          {bloomLabel && (
            <span
              style={{
                padding: `${px(3)}px ${px(12)}px`,
                borderRadius: px(999),
                backgroundColor: theme.surface_color,
                border: `${Math.max(1, px(1))}px solid ${theme.border_color || "rgba(148,163,184,0.25)"}`,
                fontSize: px(15),
              }}
            >
              Bloom · {bloomLabel}
            </span>
          )}
        </div>

        <h1
          style={{
            fontSize: px(titleTypo.fontSize),
            fontWeight: 700,
            lineHeight: titleTypo.lineHeight,
            color: theme.primary_color,
            margin: 0,
            display: "-webkit-box",
            WebkitLineClamp: titleTypo.maxLines,
            WebkitBoxOrient: "vertical",
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          {slide.title}
        </h1>

        {slide.subtitle && (
          <p
            style={{
              fontSize: px(isTitleSlide ? 30 : 25),
              color: theme.muted_text_color,
              marginTop: px(12),
              marginBottom: 0,
              lineHeight: 1.4,
            }}
          >
            {slide.subtitle}
          </p>
        )}
      </div>

      {/* Main Content Stage */}
      {!isTitleSlide && (
        <div
          style={{
            flex: 1,
            display: "flex",
            flexDirection: isVisualFocus ? "column" : "row",
            gap: px(42),
            alignItems: "center",
            opacity: contentOpacity,
            margin: `${px(hasSubtitle ? 16 : 24)}px 0`,
            minHeight: 0,
            overflow: "hidden",
          }}
        >
          {slide.layout === "two_column" ? (
            <>
              {[slide.left_column, slide.right_column].map((colItems, colIdx) => (
                <div
                  key={colIdx}
                  style={{
                    flex: 1,
                    alignSelf: "stretch",
                    backgroundColor: theme.surface_color,
                    border: `${Math.max(1, px(1))}px solid ${theme.border_color || "rgba(148,163,184,0.22)"}`,
                    padding: px(twoColTypo.padding),
                    borderRadius: px(20),
                    fontSize: px(twoColTypo.fontSize),
                    lineHeight: twoColTypo.lineHeight,
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                    overflow: "hidden",
                  }}
                >
                  {(colItems || []).map((item, i) => (
                    <div
                      key={i}
                      style={{
                        opacity: getItemOpacity(i + colIdx * 2),
                        marginBottom: i < colItems.length - 1 ? px(twoColTypo.itemMarginBottom) : 0,
                        display: "flex",
                        gap: px(twoColTypo.gap),
                      }}
                    >
                      <span style={{ color: theme.primary_color, fontWeight: 700 }}>▸</span>
                      <span>{item}</span>
                    </div>
                  ))}
                </div>
              ))}
            </>
          ) : isVisualFocus ? (
            <>
              {hasImageSlot && (
                <div
                  style={{
                    flex: 1,
                    width: "100%",
                    minHeight: 0,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {imageElement(hasSubtitle ? 360 : 460)}
                </div>
              )}
              {cards.length > 0 && (
                <div
                  style={{
                    width: "100%",
                    ...(hasImageSlot ? {} : { alignSelf: "stretch", alignContent: "center" }),
                    display: "grid",
                    gridTemplateColumns: `repeat(${cardColumns}, 1fr)`,
                    gap: px(cards.length >= 6 ? 14 : 20),
                  }}
                >
                  {cards.map((b, i) => (
                    <div
                      key={i}
                      style={{
                        opacity: getItemOpacity(i),
                        backgroundColor: theme.surface_color,
                        padding: `${px(16)}px ${px(22)}px`,
                        borderRadius: px(14),
                        fontSize: px(22),
                        border: `${Math.max(1, px(1))}px solid ${theme.border_color || "rgba(148,163,184,0.2)"}`,
                        ...(hasImageSlot
                          ? {}
                          : cards.length >= 6
                            ? {
                                minHeight: px(140),
                                display: "flex",
                                alignItems: "center",
                                gap: px(12),
                                padding: `${px(18)}px ${px(24)}px`,
                                fontSize: px(24),
                                lineHeight: 1.38,
                              }
                            : {
                                minHeight: px(200),
                                display: "flex",
                                alignItems: "center",
                                gap: px(14),
                                padding: `${px(28)}px ${px(32)}px`,
                                fontSize: px(29),
                                lineHeight: 1.45,
                              }),
                      }}
                    >
                      <span style={{ color: theme.primary_color, fontWeight: 700 }}>▸ </span>
                      {hasImageSlot ? b : <span>{b}</span>}
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <>
              <div style={{ flex: 1, minWidth: 0 }}>
                {/* TODO(PR-DS-04): Vẽ slide.elements qua ElementRenderer (theorem_box,
                    formula_legend, step_derivation, pitfall_alert); không có elements thì vẽ như
                    cũ. */}
                {/* TODO(PR-DS-05): Thêm code_spotlight, io_trace, flow_diagram, complexity_chips
                    vào ElementRenderer. */}
                {/* TODO(PR-DS-06): Thêm stat_cards, timeline_strip, cause_effect_matrix,
                    source_quote. */}
                {/* TODO(PR-DS-07): Thêm khối Ngoại ngữ và khối dùng chung; đủ 19 case trong
                    ElementRenderer. */}
                {/* Formula Block (STEM) */}
                {slide.formula_latex && (
                  <div
                    style={{
                      backgroundColor: theme.surface_color,
                      padding: `${px(24)}px ${px(32)}px`,
                      borderRadius: px(16),
                      borderLeft: `${Math.max(4, px(6))}px solid ${theme.primary_color}`,
                      fontSize: px(34),
                      marginBottom: px(24),
                      overflowX: "hidden",
                    }}
                  >
                    {formulaHtml ? (
                      <div dangerouslySetInnerHTML={{ __html: formulaHtml }} />
                    ) : (
                      <code
                        style={{
                          fontFamily: theme.mono_font_family || "monospace",
                          color: theme.accent_color,
                        }}
                      >
                        {slide.formula_latex}
                      </code>
                    )}
                  </div>
                )}

                {/* Code Block (Computer Science) */}
                {slide.code_block && codeTypo && (
                  <div
                    style={{
                      backgroundColor: theme.code_background || "#020617",
                      borderRadius: px(16),
                      border: `${Math.max(1, px(1))}px solid ${theme.border_color || "rgba(148,163,184,0.28)"}`,
                      marginBottom: px(codeTypo.marginBottom),
                      overflow: "hidden",
                    }}
                  >
                    {slide.code_language && (
                      <div
                        style={{
                          padding: `${px(codeTypo.headerPaddingY)}px ${px(20)}px`,
                          fontSize: px(16),
                          textTransform: "uppercase",
                          letterSpacing: `${Number((1.2 * scale).toFixed(2))}px`,
                          color: "#94a3b8",
                          borderBottom: `${Math.max(1, px(1))}px solid rgba(148,163,184,0.18)`,
                          backgroundColor: "rgba(255,255,255,0.03)",
                        }}
                      >
                        {slide.code_language}
                      </div>
                    )}
                    <pre
                      style={{
                        margin: 0,
                        padding: px(codeTypo.padding),
                        fontSize: px(codeTypo.fontSize),
                        lineHeight: codeTypo.lineHeight,
                        color: "#e2e8f0",
                        fontFamily: theme.mono_font_family || "monospace",
                        whiteSpace: "pre-wrap",
                      }}
                    >
                      <code>{slide.code_block}</code>
                    </pre>
                  </div>
                )}

                {/* Bullets / Summary Cards */}
                {slide.bullets.length > 0 && (
                  <div style={{ fontSize: px(bulletsTypo.fontSize), lineHeight: bulletsTypo.lineHeight }}>
                    {slide.bullets.map((b, i) => (
                      <div
                        key={i}
                        style={{
                          opacity: getItemOpacity(i),
                          marginBottom:
                            i < slide.bullets.length - 1 ? px(bulletsTypo.itemMarginBottom) : 0,
                          display: "flex",
                          gap: px(bulletsTypo.gap),
                          ...(slide.layout === "summary"
                            ? {
                                backgroundColor: theme.surface_color,
                                padding: `${px(bulletsTypo.summaryPaddingY)}px ${px(bulletsTypo.summaryPaddingX)}px`,
                                borderRadius: px(14),
                                border: `${Math.max(1, px(1))}px solid ${theme.border_color || "rgba(148,163,184,0.2)"}`,
                              }
                            : {}),
                        }}
                      >
                        <span style={{ color: theme.primary_color, fontWeight: 700 }}>
                          {slide.layout === "summary" ? "✓" : "▸"}
                        </span>
                        <span>{b}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {hasImageSlot && (
                <div
                  style={{
                    flex: 0.88,
                    alignSelf: "stretch",
                    minWidth: 0,
                    display: "flex",
                    justifyContent: "center",
                    alignItems: "center",
                  }}
                >
                  {imageElement(hasSubtitle ? 420 : 520)}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Subtitle Overlay (Broadcast-grade caption bar inside bottom safe-zone) */}
      {hasSubtitle && (
        <div
          style={{
            position: "absolute",
            left: "10%",
            right: "10%",
            bottom: px(SUBTITLE_BOTTOM_OFFSET_PX),
            display: "flex",
            justifyContent: "center",
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(2, 6, 23, 0.84)",
              color: "#f8fafc",
              padding: `${px(10)}px ${px(24)}px`,
              borderRadius: px(12),
              fontSize: px(24),
              lineHeight: 1.38,
              textAlign: "center",
              maxWidth: "100%",
              boxShadow: `0 ${px(8)}px ${px(24)}px rgba(0,0,0,0.35)`,
              display: "-webkit-box",
              WebkitLineClamp: 2,
              WebkitBoxOrient: "vertical",
              overflow: "hidden",
            }}
          >
            {subtitleText}
          </div>
        </div>
      )}

      {/* Callout + Subtitle Safe-Zone + Grounded Citation Footer */}
      <div>
        {slide.callout && (
          <div
            style={{
              backgroundColor: theme.surface_color,
              borderLeft: `${Math.max(4, px(5))}px solid ${theme.primary_color}`,
              padding: `${px(15)}px ${px(24)}px`,
              borderRadius: px(12),
              fontSize: px(23),
              marginBottom: px(hasSubtitle ? 12 : 18),
              textAlign: isTitleSlide ? "center" : "left",
            }}
          >
            {slide.callout}
          </div>
        )}

        {hasSubtitle && (
          <div style={{ height: px(SUBTITLE_SAFE_ZONE_PX), flexShrink: 0 }} aria-hidden />
        )}

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            borderTop: `${Math.max(1, px(1))}px solid ${theme.border_color || "rgba(148,163,184,0.24)"}`,
            paddingTop: px(14),
            fontSize: px(19),
            color: theme.muted_text_color,
          }}
        >
          <span>
            {deck.deck_title}
            {showCitations && slide.source_citations?.length
              ? ` · Nguồn: ${slide.source_citations.join(", ")}`
              : ""}
          </span>
          <span>
            Slide {slide.slide_number} / {totalSlides}
          </span>
        </div>
      </div>
    </div>
  );
};

/**
 * Responsive 16:9 wrapper that scales the canonical 1920x1080 SlideCanvas smoothly
 * into any container width inside the Next.js Studio Live Preview.
 */
// TODO(PR-FE-13): Trình chiếu dùng khung này: truyền chế độ ẩn khung chờ hình.
export function ResponsiveSlideViewport({
  className,
  ...canvasProps
}: Omit<SlideCanvasProps, "width" | "height"> & { className?: string }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [scale, setScale] = useState(0.42);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const update = () => {
      const w = el.clientWidth;
      if (w > 0) setScale(w / 1920);
    };
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  return (
    <div
      ref={containerRef}
      className={className}
      style={{
        position: "relative",
        width: "100%",
        aspectRatio: "16 / 9",
        overflow: "hidden",
        borderRadius: 14,
      }}
    >
      <div
        style={{
          width: 1920,
          height: 1080,
          transform: `scale(${scale})`,
          transformOrigin: "top left",
        }}
      >
        <SlideCanvas {...canvasProps} width={1920} height={1080} />
      </div>
    </div>
  );
};
