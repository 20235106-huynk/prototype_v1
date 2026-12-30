import React, { useEffect, useRef, useState } from "react";
import type { SlideDeckSpec, SlideSpec } from "../types/slide";
import { BLOOM_LEVEL_META, resolveSlideTheme } from "../tokens/slide-themes";
import {
  fitSlide,
  hasImageSlot as slideHasImageSlot,
  SLIDE_SIZES,
  SUBTITLE_ZONE,
  textColumnWidth,
} from "./fit-slide";
import { ELEMENT_SIZES, shownElements } from "./elements/element-fit";
import { ElementRenderer } from "./elements/ElementRenderer";
import { InlineMathText } from "./elements/StemElements";
import { SlideBackdropMotif } from "./SlideBackdropMotif";
import { answerRevealed } from "./element-motion";
import { SlideText, SlideTextScope } from "./slide-text";

export interface SlideMotionState {
  headerOpacity?: number;
  headerTranslateY?: number;
  contentOpacity?: number;
  getItemOpacity?: (index: number) => number;
  /** Tiến độ slide 0..1 trong video; trên web mặc định coi như 1 (hiện đủ). */
  progressRatio?: number;
  /** Độ mờ 0..1 của bước thứ step trong tổng total bước; trên web mặc định 1. */
  getStepProgress?: (step: number, total: number) => number;
}

export interface SlideCanvasProps {
  slide: SlideSpec;
  deck: Pick<
    SlideDeckSpec,
    "deck_title" | "pedagogical_framework" | "theme" | "background_motif"
  >;
  totalSlides: number;
  /** Logical canvas width (default 1920). Use 1280 for 720p renders. */
  width?: number;
  /** Logical canvas height (default 1080). Use 720 for 720p renders. */
  height?: number;
  showCitations?: boolean;
  /** Hiện đáp án đúng của mini_quiz (mặc định true; tắt khi chưa muốn lộ đáp án). */
  revealAnswer?: boolean;
  /** Chỉ màn soạn bật: trình chiếu và video không được lộ khung trống cho học sinh. */
  showImagePlaceholder?: boolean;
  subtitleText?: string | null;
  /** Video bật phụ đề thì truyền true cho mọi khung hình để cỡ chữ không nhảy giữa chừng. */
  reserveSubtitleSpace?: boolean;
  motion?: SlideMotionState;
  renderImage?: (
    src: string,
    alt: string,
    style: React.CSSProperties
  ) => React.ReactNode;
  renderFormulaHtml?: (latex: string, inline?: boolean) => string | null;
}

export function SlideCanvas({
  slide,
  deck,
  totalSlides,
  width = 1920,
  height = 1080,
  showCitations = true,
  revealAnswer = true,
  showImagePlaceholder = false,
  subtitleText = null,
  reserveSubtitleSpace = Boolean(subtitleText),
  motion,
  renderImage,
  renderFormulaHtml,
}: SlideCanvasProps) {
  const theme = resolveSlideTheme(deck.theme);
  const scale = width / 1920;
  const px = (val: number) => Math.round(val * scale);
  /** Cỡ chữ không làm tròn, để 720p và 1080p ngắt dòng giống nhau. */
  const textPx = (val: number) => val * scale;
  const fit = fitSlide(slide, {
    deckTitle: deck.deck_title,
    showCitations,
    showImagePlaceholder,
    reserveSubtitleSpace,
  });
  /** Như px và textPx nhưng cho vùng nội dung: thu nhỏ thêm khi nhiều chữ. */
  const bodyPx = (val: number) => px(val * fit.bodyScale);
  const bodyTextPx = (val: number) => textPx(val * fit.bodyScale);
  const { page, subtitle, callout, footer, stage, bullet: bulletSizes } = SLIDE_SIZES;
  const formulaBox = SLIDE_SIZES.formula;
  const codeBox = SLIDE_SIZES.code;

  const headerOpacity = motion?.headerOpacity ?? 1;
  const headerY = motion?.headerTranslateY ?? 0;
  const contentOpacity = motion?.contentOpacity ?? 1;
  const getItemOpacity = motion?.getItemOpacity ?? (() => 1);

  /** Câu chữ của slide, công thức viết giữa `$...$` được vẽ ra. */
  const prose = (path: string, text: string) => (
    <InlineMathText path={path} text={text} theme={theme} renderFormulaHtml={renderFormulaHtml} />
  );

  const formulaHtml = slide.formula_latex && renderFormulaHtml
    ? renderFormulaHtml(slide.formula_latex)
    : null;

  const bloomLabel = slide.bloom_level
    ? BLOOM_LEVEL_META[slide.bloom_level]?.label ?? slide.bloom_level
    : null;

  const isTitleSlide = slide.layout === "title";
  const isVisualFocus = slide.layout === "visual_focus";

  const hasImageSlot = slideHasImageSlot(slide, showImagePlaceholder);
  const elements = shownElements(slide);
  const contentWidth = textColumnWidth(hasImageSlot);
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
          <span style={{ fontSize: textPx(28), fontWeight: 700 }}>Chưa có hình</span>
          {slide.image_hint && (
            <span style={{ fontSize: textPx(23), lineHeight: 1.4 }}>{slide.image_hint}</span>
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
      boxShadow: "0 16px 40px rgba(0,0,0,0.22)",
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
        isolation: "isolate",
        width,
        height,
        backgroundColor: theme.background_color,
        color: theme.text_color,
        fontFamily: theme.font_family,
        padding: `${px(page.paddingTop)}px ${px(page.paddingX)}px ${px(
          reserveSubtitleSpace ? SUBTITLE_ZONE : page.paddingBottom
        )}px`,
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        overflow: "hidden",
        boxSizing: "border-box",
      }}
    >
      <SlideBackdropMotif motif={deck.background_motif} theme={theme} scale={scale} />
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
          marginTop: isTitleSlide ? px(130) : 0,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: px(10),
            fontSize: textPx(18),
            fontWeight: 600,
            textTransform: "uppercase",
            letterSpacing: 1.8,
            color: theme.accent_color,
            marginBottom: px(12),
          }}
        >
          <span>{deck.pedagogical_framework}</span>
          {bloomLabel && (
            <span
              style={{
                padding: `${px(3)}px ${px(12)}px`,
                borderRadius: 999,
                backgroundColor: theme.surface_color,
                border: `1px solid ${theme.border_color || "rgba(148,163,184,0.25)"}`,
                fontSize: textPx(15),
              }}
            >
              Bloom · {bloomLabel}
            </span>
          )}
        </div>

        <h1
          style={{
            fontSize: textPx(fit.titleSize),
            overflowWrap: "anywhere",
            fontWeight: 700,
            lineHeight: SLIDE_SIZES.title.lineHeight,
            color: theme.primary_color,
            margin: 0,
          }}
        >
          {prose("title", slide.title)}
        </h1>

        {slide.subtitle && (
          <p
            style={{
              fontSize: textPx(isTitleSlide ? 30 : subtitle.fontSize),
              color: theme.muted_text_color,
              marginTop: px(subtitle.marginTop),
              marginBottom: 0,
              lineHeight: subtitle.lineHeight,
            }}
          >
            {prose("subtitle", slide.subtitle)}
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
            gap: px(stage.columnGap),
            alignItems: "center",
            opacity: contentOpacity,
            margin: `${px(stage.marginY)}px 0`,
            minHeight: 0,
            overflowWrap: "anywhere",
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
                    border: `1px solid ${theme.border_color || "rgba(148,163,184,0.22)"}`,
                    padding: bodyPx(fit.column.padding),
                    borderRadius: px(20),
                    fontSize: bodyTextPx(fit.column.fontSize),
                    lineHeight: fit.column.lineHeight,
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                  }}
                >
                  {(colItems || []).map((item, i) => (
                    <div
                      key={i}
                      style={{
                        opacity: getItemOpacity(i + colIdx * 2),
                        marginBottom: i < colItems.length - 1 ? bodyPx(fit.column.gap) : 0,
                        display: "flex",
                        gap: bodyPx(SLIDE_SIZES.columnMarkerGap),
                      }}
                    >
                      <span style={{ color: theme.primary_color, fontWeight: 700 }}>▸</span>
                      <span>
                        {prose(`${colIdx === 0 ? "left_column" : "right_column"}.${i}`, item)}
                      </span>
                    </div>
                  ))}
                </div>
              ))}
            </>
          ) : isVisualFocus ? (
            <>
              {hasImageSlot && (
                <div
                  data-slide-image=""
                  style={{
                    flex: 1,
                    width: "100%",
                    minHeight: 0,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {imageElement(fit.imageMaxHeight)}
                </div>
              )}
              {cards.length > 0 && (
                <div
                  style={{
                    width: "100%",
                    ...(hasImageSlot ? {} : { alignSelf: "stretch", alignContent: "center" }),
                    display: "grid",
                    gridTemplateColumns: `repeat(${cardColumns}, 1fr)`,
                    gap: bodyPx(fit.card.gap),
                  }}
                >
                  {cards.map((b, i) => (
                    <div
                      key={i}
                      style={{
                        opacity: getItemOpacity(i),
                        backgroundColor: theme.surface_color,
                        padding: `${bodyPx(fit.card.padY)}px ${bodyPx(fit.card.padX)}px`,
                        borderRadius: px(14),
                        fontSize: bodyTextPx(fit.card.fontSize),
                        lineHeight: fit.card.lineHeight,
                        border: `1px solid ${theme.border_color || "rgba(148,163,184,0.2)"}`,
                        ...(hasImageSlot
                          ? {}
                          : {
                              minHeight: bodyPx(fit.card.minHeight),
                              display: "flex",
                              alignItems: "center",
                              gap: bodyPx(bulletSizes.markerGap),
                            }),
                      }}
                    >
                      <span style={{ color: theme.primary_color, fontWeight: 700 }}>▸ </span>
                      {hasImageSlot ? (
                        prose(`bullets.${i}`, b)
                      ) : (
                        <span>
                          {prose(`bullets.${i}`, b)}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <>
              <div style={{ flex: 1, minWidth: 0 }}>
                {/* Formula Block (STEM) */}
                {slide.formula_latex && (
                  <div
                    style={{
                      backgroundColor: theme.surface_color,
                      padding: `${px(formulaBox.padY)}px ${px(formulaBox.padX)}px`,
                      borderRadius: px(16),
                      borderLeft: `${Math.max(4, px(formulaBox.border))}px solid ${theme.primary_color}`,
                      fontSize: bodyTextPx(fit.formulaSize),
                      marginBottom: bodyPx(SLIDE_SIZES.blockGap),
                      overflowX: "hidden",
                    }}
                  >
                    <SlideText
                      path="formula_latex"
                      value={slide.formula_latex}
                      kind="formula"
                      block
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
                    </SlideText>
                  </div>
                )}

                {/* Code Block (Computer Science) */}
                {slide.code_block && (
                  <div
                    style={{
                      backgroundColor: theme.code_background || "#020617",
                      borderRadius: px(16),
                      border: `1px solid ${theme.border_color || "rgba(148,163,184,0.28)"}`,
                      marginBottom: bodyPx(SLIDE_SIZES.blockGap),
                      overflow: "hidden",
                    }}
                  >
                    {slide.code_language && (
                      <div
                        style={{
                          padding: `${bodyPx(codeBox.barPadY)}px ${bodyPx(codeBox.barPadX)}px`,
                          fontSize: bodyTextPx(codeBox.barFontSize),
                          textTransform: "uppercase",
                          letterSpacing: 1.2,
                          color: "#94a3b8",
                          borderBottom: "1px solid rgba(148,163,184,0.18)",
                          backgroundColor: "rgba(255,255,255,0.03)",
                        }}
                      >
                        {slide.code_language}
                      </div>
                    )}
                    <pre
                      style={{
                        margin: 0,
                        padding: bodyPx(codeBox.padding),
                        fontSize: bodyTextPx(fit.code.fontSize),
                        lineHeight: fit.code.lineHeight,
                        color: "#e2e8f0",
                        fontFamily: theme.mono_font_family || "monospace",
                        whiteSpace: "pre-wrap",
                        tabSize: 4,
                      }}
                    >
                      {/* Trình duyệt đặt phông riêng cho thẻ code; phải theo phông của <pre> như lúc ước cỡ chữ. */}
                      <code style={{ fontFamily: "inherit" }}>
                        <SlideText path="code_block" value={slide.code_block} kind="multiline" />
                      </code>
                    </pre>
                  </div>
                )}

                {/* Khối thành phần chuyên môn */}
                {elements.length > 0 && (
                  <div
                    style={{
                      display: "flex",
                      flexDirection: "column",
                      gap: bodyPx(ELEMENT_SIZES.gap),
                      marginBottom: slide.bullets.length > 0 ? bodyPx(ELEMENT_SIZES.gap) : 0,
                    }}
                  >
                    {elements.map((element, idx) => {
                      const index = slide.elements!.indexOf(element);
                      return (
                        <SlideTextScope key={idx} path={`elements.${index}`}>
                          {/* Thẻ đánh dấu để màn soạn biết bấm vào khối nào, không chiếm chỗ khi dàn trang. */}
                          <div data-slide-element={index} style={{ display: "contents" }}>
                            <ElementRenderer
                              element={element}
                              theme={theme}
                              bodyPx={bodyPx}
                              bodyTextPx={bodyTextPx}
                              contentWidth={contentWidth}
                              showCitations={showCitations}
                              revealAnswer={revealAnswer && answerRevealed(motion)}
                              getStepProgress={motion?.getStepProgress}
                              renderFormulaHtml={renderFormulaHtml}
                            />
                          </div>
                        </SlideTextScope>
                      );
                    })}
                  </div>
                )}

                {/* Bullets / Summary Cards */}
                {slide.bullets.length > 0 && (
                  <div
                    style={{
                      fontSize: bodyTextPx(fit.bullet.fontSize),
                      lineHeight: fit.bullet.lineHeight,
                    }}
                  >
                    {slide.bullets.map((b, i) => (
                      <div
                        key={i}
                        style={{
                          opacity: getItemOpacity(i),
                          marginBottom: i < slide.bullets.length - 1 ? bodyPx(fit.bullet.gap) : 0,
                          display: "flex",
                          gap: bodyPx(bulletSizes.markerGap),
                          ...(slide.layout === "summary"
                            ? {
                                backgroundColor: theme.surface_color,
                                padding: `${bodyPx(bulletSizes.summaryPadY)}px ${bodyPx(bulletSizes.summaryPadX)}px`,
                                borderRadius: px(14),
                                border: `1px solid ${theme.border_color || "rgba(148,163,184,0.2)"}`,
                              }
                            : {}),
                        }}
                      >
                        <span style={{ color: theme.primary_color, fontWeight: 700 }}>
                          {slide.layout === "summary" ? "✓" : "▸"}
                        </span>
                        <span>
                          {prose(`bullets.${i}`, b)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {hasImageSlot && (
                <div
                  data-slide-image=""
                  style={{
                    flex: SLIDE_SIZES.image.flex,
                    alignSelf: "stretch",
                    minWidth: 0,
                    display: "flex",
                    justifyContent: "center",
                    alignItems: "center",
                  }}
                >
                  {imageElement(fit.imageMaxHeight)}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Phụ đề nằm trong vùng SUBTITLE_ZONE đã chừa ở đáy, dưới chân trang. */}
      {subtitleText && (
        <div
          style={{
            position: "absolute",
            left: "10%",
            right: "10%",
            bottom: px(20),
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
              fontSize: textPx(24),
              lineHeight: 1.4,
              textAlign: "center",
              maxWidth: "100%",
              boxShadow: "0 8px 24px rgba(0,0,0,0.35)",
            }}
          >
            {subtitleText}
          </div>
        </div>
      )}

      {/* Callout + Grounded Citation Footer */}
      <div>
        {slide.callout && (
          <div
            style={{
              backgroundColor: theme.surface_color,
              borderLeft: `${Math.max(4, px(callout.border))}px solid ${theme.primary_color}`,
              padding: `${px(callout.padY)}px ${px(callout.padX)}px`,
              borderRadius: px(12),
              fontSize: textPx(callout.fontSize),
              marginBottom: px(callout.marginBottom),
              textAlign: isTitleSlide ? "center" : "left",
            }}
          >
            {prose("callout", slide.callout)}
          </div>
        )}

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            borderTop: `1px solid ${theme.border_color || "rgba(148,163,184,0.24)"}`,
            paddingTop: px(footer.paddingTop),
            fontSize: textPx(footer.fontSize),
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
        // "clip" để trình duyệt không tự cuộn slide khi con trỏ vào một dòng chữ;
        // minHeight giữ đúng tỉ lệ vì khung bên trong cao 1080px.
        overflow: "clip",
        minHeight: 0,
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
