import React from "react";
import type {
  KeyTakeawaysElement,
  MiniQuizElement,
  ObjectiveListElement,
} from "../../types/elements";
import { BLOOM_LEVEL_META } from "../../tokens/slide-themes";
import { SlideText } from "../slide-text";
import { InlineMathText, type ElementRenderContext } from "./StemElements";
import { GENERAL_SIZES, miniQuizColumns, quizOptionLetter } from "./general-fit.ts";

export function ObjectiveList({
  element,
  ctx,
}: {
  element: ObjectiveListElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, renderFormulaHtml } = ctx;
  const s = GENERAL_SIZES.objectiveList;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const title = element.title?.trim() || "Mục tiêu bài học";

  return (
    <div
      data-element="objective_list"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(GENERAL_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      <div
        style={{
          fontSize: bodyTextPx(s.titleFontSize),
          fontWeight: 700,
          lineHeight: s.titleLineHeight,
          color: theme.primary_color,
        }}
      >
        <SlideText path="title" value={element.title}>
          {title}
        </SlideText>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: bodyPx(s.rowGap) }}>
        {element.items.map((item, idx) => {
          const bloom = item.bloom_level
            ? BLOOM_LEVEL_META[item.bloom_level]?.label ?? item.bloom_level
            : null;

          return (
            <div
              key={idx}
              style={{
                boxSizing: "border-box",
                backgroundColor: theme.surface_color,
                border: `1px solid ${border}`,
                borderRadius: bodyPx(12),
                padding: `${bodyPx(s.rowPadY)}px ${bodyPx(s.rowPadX)}px`,
                display: "flex",
                alignItems: "baseline",
                gap: bodyPx(s.badgeGap),
              }}
            >
              {bloom && item.bloom_level && (
                <span
                  data-bloom={item.bloom_level}
                  style={{
                    flexShrink: 0,
                    minWidth: bodyPx(s.badgeWidth),
                    boxSizing: "border-box",
                    textAlign: "center",
                    fontSize: bodyTextPx(s.badgeFontSize),
                    fontWeight: 700,
                    lineHeight: 1.25,
                    color: theme.primary_color,
                    backgroundColor: theme.surface_color,
                    border: `1px solid ${theme.primary_color}`,
                    borderRadius: bodyPx(8),
                    padding: `${bodyPx(s.badgePadY)}px ${bodyPx(s.badgePadX)}px`,
                  }}
                >
                  {bloom}
                </span>
              )}
              <div
                style={{
                  flex: 1,
                  minWidth: 0,
                  fontSize: bodyTextPx(s.textFontSize),
                  lineHeight: s.textLineHeight,
                  color: theme.text_color,
                }}
              >
                <InlineMathText
                  path={`items.${idx}.text`}
                  text={item.text}
                  theme={theme}
                  renderFormulaHtml={renderFormulaHtml}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function KeyTakeaways({
  element,
  ctx,
}: {
  element: KeyTakeawaysElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, renderFormulaHtml } = ctx;
  const s = GENERAL_SIZES.keyTakeaways;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const title = element.title?.trim() || "Ghi nhớ";

  return (
    <div
      data-element="key_takeaways"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(GENERAL_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      <div
        style={{
          fontSize: bodyTextPx(s.titleFontSize),
          fontWeight: 700,
          lineHeight: s.titleLineHeight,
          color: theme.primary_color,
        }}
      >
        <SlideText path="title" value={element.title}>
          {title}
        </SlideText>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: bodyPx(s.rowGap) }}>
        {element.items.map((item, idx) => (
          <div
            key={idx}
            style={{
              boxSizing: "border-box",
              backgroundColor: theme.surface_color,
              border: `1px solid ${border}`,
              borderRadius: bodyPx(12),
              padding: `${bodyPx(s.rowPadY)}px ${bodyPx(s.rowPadX)}px`,
              display: "flex",
              alignItems: "baseline",
              gap: bodyPx(s.markerGap),
            }}
          >
            <span
              style={{
                width: bodyPx(s.markerWidth),
                flexShrink: 0,
                fontSize: bodyTextPx(s.textFontSize),
                fontWeight: 800,
                color: theme.primary_color,
              }}
            >
              ✓
            </span>
            <div
              style={{
                flex: 1,
                minWidth: 0,
                fontSize: bodyTextPx(s.textFontSize),
                lineHeight: s.textLineHeight,
                color: theme.text_color,
              }}
            >
              <InlineMathText
                path={`items.${idx}`}
                text={item}
                theme={theme}
                renderFormulaHtml={renderFormulaHtml}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function MiniQuiz({
  element,
  ctx,
}: {
  element: MiniQuizElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth, renderFormulaHtml } = ctx;
  const revealAnswer = ctx.revealAnswer ?? true;
  const s = GENERAL_SIZES.miniQuiz;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const invertedText = theme.is_dark ? theme.background_color : theme.surface_color;
  const cols = miniQuizColumns(contentWidth);
  const letterPx = Math.max(16, bodyPx(s.letterSize));
  const correctLetter = quizOptionLetter(element.correct_index);

  return (
    <div
      data-element="mini_quiz"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(GENERAL_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      <div
        style={{
          fontSize: bodyTextPx(s.questionFontSize),
          fontWeight: 700,
          lineHeight: s.questionLineHeight,
          color: theme.text_color,
        }}
      >
        <InlineMathText
          path="question"
          text={element.question}
          theme={theme}
          renderFormulaHtml={renderFormulaHtml}
        />
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`,
          gap: bodyPx(s.optionGap),
        }}
      >
        {element.options.map((option, idx) => {
          const isCorrect = revealAnswer && idx === element.correct_index;
          const letter = quizOptionLetter(idx);

          return (
            <div
              key={idx}
              data-option={idx}
              data-correct={isCorrect ? "true" : undefined}
              style={{
                boxSizing: "border-box",
                minWidth: 0,
                backgroundColor: theme.surface_color,
                border: `${Math.max(2, bodyPx(2))}px solid ${
                  isCorrect ? theme.primary_color : border
                }`,
                borderRadius: bodyPx(12),
                padding: `${bodyPx(s.optionPadY)}px ${bodyPx(s.optionPadX)}px`,
                display: "flex",
                alignItems: "center",
                gap: bodyPx(s.letterGap),
              }}
            >
              <span
                style={{
                  width: letterPx,
                  height: letterPx,
                  borderRadius: "50%",
                  flexShrink: 0,
                  boxSizing: "border-box",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: bodyTextPx(s.letterFontSize),
                  fontWeight: 800,
                  backgroundColor: isCorrect ? theme.primary_color : theme.surface_color,
                  color: isCorrect ? invertedText : theme.primary_color,
                  border: `1px solid ${theme.primary_color}`,
                }}
              >
                {letter}
              </span>

              <div
                style={{
                  flex: 1,
                  minWidth: 0,
                  fontSize: bodyTextPx(s.optionFontSize),
                  lineHeight: s.optionLineHeight,
                  color: theme.text_color,
                }}
              >
                <InlineMathText
                  path={`options.${idx}`}
                  text={option}
                  theme={theme}
                  renderFormulaHtml={renderFormulaHtml}
                />
              </div>

              {isCorrect && (
                <span
                  style={{
                    flexShrink: 0,
                    fontSize: bodyTextPx(s.optionFontSize),
                    fontWeight: 800,
                    color: theme.primary_color,
                  }}
                >
                  ✓
                </span>
              )}
            </div>
          );
        })}
      </div>

      {/* Luôn giữ chỗ để bật/tắt đáp án không làm nhảy cỡ chữ. */}
      <div
        data-explanation=""
        aria-hidden={revealAnswer ? undefined : "true"}
        style={{
          boxSizing: "border-box",
          backgroundColor: theme.surface_color,
          border: `1px solid ${border}`,
          borderLeft: `${Math.max(4, bodyPx(4))}px solid ${theme.primary_color}`,
          borderRadius: bodyPx(10),
          padding: `${bodyPx(s.explPadY)}px ${bodyPx(s.explPadX)}px`,
          fontSize: bodyTextPx(s.explFontSize),
          lineHeight: s.explLineHeight,
          color: theme.text_color,
          visibility: revealAnswer ? "visible" : "hidden",
        }}
      >
        <strong style={{ color: theme.primary_color, fontWeight: 700 }}>
          Đáp án {correctLetter}
        </strong>
        {element.explanation?.trim() && (
          <>
            {": "}
            <InlineMathText
              path="explanation"
              text={element.explanation.trim()}
              theme={theme}
              renderFormulaHtml={renderFormulaHtml}
            />
          </>
        )}
      </div>
    </div>
  );
}
