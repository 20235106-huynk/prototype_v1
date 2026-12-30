import React from "react";
import type {
  DialogueBubblesElement,
  ErrorCorrectionPairElement,
  GrammarPatternElement,
  VocabCardElement,
} from "../../types/elements";
import { SlideText } from "../slide-text";
import type { ElementRenderContext } from "./StemElements";
import {
  LANGUAGE_SIZES,
  diffErrorPair,
  resolveDialogueSides,
  shouldShowPlusBetween,
  splitVocabExample,
  vocabCardColumns,
} from "./language-fit.ts";

export function VocabCard({
  element,
  ctx,
}: {
  element: VocabCardElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx, contentWidth } = ctx;
  const s = LANGUAGE_SIZES.vocabCard;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const cols = vocabCardColumns(element.items.length, contentWidth);

  return (
    <div
      data-element="vocab_card"
      style={{
        boxSizing: "border-box",
        width: "100%",
        display: "grid",
        gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`,
        gap: bodyPx(s.gridGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      {element.items.map((item, idx) => {
        const exampleParts = item.example?.trim()
          ? splitVocabExample(item.example, item.term)
          : null;

        return (
          <div
            key={idx}
            data-vocab={idx}
            style={{
              boxSizing: "border-box",
              minWidth: 0,
              backgroundColor: theme.surface_color,
              border: `1px solid ${border}`,
              borderLeft: `${Math.max(4, bodyPx(s.accentBorder))}px solid ${theme.primary_color}`,
              borderRadius: bodyPx(LANGUAGE_SIZES.radius),
              padding: `${bodyPx(s.cardPadY)}px ${bodyPx(s.cardPadX)}px`,
              display: "flex",
              flexDirection: "column",
              gap: bodyPx(s.innerGap),
            }}
          >
            <div
              style={{
                display: "flex",
                flexWrap: "wrap",
                alignItems: "baseline",
                columnGap: bodyPx(s.headerGap),
                rowGap: bodyPx(4),
              }}
            >
              <span
                style={{
                  fontSize: bodyTextPx(s.termFontSize),
                  fontWeight: 800,
                  lineHeight: s.termLineHeight,
                  color: theme.primary_color,
                }}
              >
                <SlideText path={`items.${idx}.term`} value={item.term} />
              </span>
              {item.part_of_speech?.trim() && (
                <span
                  style={{
                    fontSize: bodyTextPx(s.posFontSize),
                    fontWeight: 600,
                    color: theme.muted_text_color,
                    backgroundColor: theme.surface_color,
                    border: `1px solid ${border}`,
                    borderRadius: bodyPx(8),
                    padding: `${bodyPx(s.posPadY)}px ${bodyPx(s.posPadX)}px`,
                  }}
                >
                  <SlideText path={`items.${idx}.part_of_speech`} value={item.part_of_speech} />
                </span>
              )}
              {item.ipa?.trim() && (
                <span
                  style={{
                    fontSize: bodyTextPx(s.ipaFontSize),
                    lineHeight: s.ipaLineHeight,
                    fontFamily: theme.font_family,
                    color: theme.muted_text_color,
                  }}
                >
                  <SlideText path={`items.${idx}.ipa`} value={item.ipa} />
                </span>
              )}
            </div>

            <div
              style={{
                fontSize: bodyTextPx(s.meaningFontSize),
                lineHeight: s.meaningLineHeight,
                color: theme.text_color,
              }}
            >
              <SlideText path={`items.${idx}.meaning`} value={item.meaning} />
            </div>

            {exampleParts && (
              <div
                style={{
                  marginTop: "auto",
                  paddingTop: bodyPx(s.examplePadTop),
                  borderTop: `1px solid ${border}`,
                  fontSize: bodyTextPx(s.exampleFontSize),
                  lineHeight: s.exampleLineHeight,
                  color: theme.muted_text_color,
                }}
              >
                <SlideText path={`items.${idx}.example`} value={item.example}>
                  {exampleParts.map((part, pIdx) =>
                    part.match ? (
                      <strong key={pIdx} style={{ color: theme.text_color, fontWeight: 700 }}>
                        {part.text}
                      </strong>
                    ) : (
                      <React.Fragment key={pIdx}>{part.text}</React.Fragment>
                    )
                  )}
                </SlideText>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

export function GrammarPattern({
  element,
  ctx,
}: {
  element: GrammarPatternElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx } = ctx;
  const s = LANGUAGE_SIZES.grammarPattern;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const invertedText = theme.is_dark ? theme.background_color : theme.surface_color;

  return (
    <div
      data-element="grammar_pattern"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(LANGUAGE_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      {element.title?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.titleFontSize),
            fontWeight: 700,
            lineHeight: s.titleLineHeight,
            color: theme.primary_color,
          }}
        >
          <SlideText path="title" value={element.title} />
        </div>
      )}

      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "flex-start",
          columnGap: bodyPx(s.slotGap),
          rowGap: bodyPx(s.slotRowGap),
        }}
      >
        {element.slots.map((slot, idx) => {
          const showPlus = idx > 0 && shouldShowPlusBetween(element.slots[idx - 1], slot);
          const highlighted = Boolean(slot.highlight);

          return (
            <React.Fragment key={idx}>
              {showPlus && (
                <span
                  data-plus=""
                  style={{
                    fontSize: bodyTextPx(s.plusFontSize),
                    fontWeight: 700,
                    lineHeight: s.slotTextLineHeight,
                    paddingTop: bodyPx(s.slotPadY),
                    color: theme.primary_color,
                    flexShrink: 0,
                  }}
                >
                  +
                </span>
              )}
              <div
                data-slot={idx}
                data-highlight={highlighted ? "true" : undefined}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  gap: bodyPx(s.roleGap),
                  maxWidth: "100%",
                  minWidth: 0,
                }}
              >
                <div
                  style={{
                    boxSizing: "border-box",
                    maxWidth: "100%",
                    backgroundColor: highlighted ? theme.primary_color : theme.surface_color,
                    color: highlighted ? invertedText : theme.text_color,
                    border: `${Math.max(1, bodyPx(2))}px solid ${
                      highlighted ? theme.primary_color : border
                    }`,
                    borderRadius: bodyPx(12),
                    padding: `${bodyPx(s.slotPadY)}px ${bodyPx(s.slotPadX)}px`,
                    fontSize: bodyTextPx(s.slotTextFontSize),
                    fontWeight: 700,
                    lineHeight: s.slotTextLineHeight,
                    textAlign: "center",
                  }}
                >
                  <SlideText path={`slots.${idx}.text`} value={slot.text} />
                </div>
                {slot.role?.trim() && (
                  <div
                    style={{
                      fontSize: bodyTextPx(s.roleFontSize),
                      lineHeight: s.roleLineHeight,
                      color: theme.muted_text_color,
                      textAlign: "center",
                    }}
                  >
                    <SlideText path={`slots.${idx}.role`} value={slot.role} />
                  </div>
                )}
              </div>
            </React.Fragment>
          );
        })}
      </div>

      {element.example?.trim() && (
        <div
          style={{
            boxSizing: "border-box",
            backgroundColor: theme.surface_color,
            border: `1px solid ${border}`,
            borderLeft: `${Math.max(3, bodyPx(4))}px solid ${theme.accent_color}`,
            borderRadius: bodyPx(10),
            padding: `${bodyPx(s.examplePadY)}px ${bodyPx(s.examplePadX)}px`,
            fontSize: bodyTextPx(s.exampleFontSize),
            lineHeight: s.exampleLineHeight,
            color: theme.text_color,
          }}
        >
          <span style={{ fontWeight: 700, color: theme.primary_color }}>Ví dụ: </span>
          <SlideText path="example" value={element.example} />
        </div>
      )}

      {element.note?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.noteFontSize),
            lineHeight: s.noteLineHeight,
            color: theme.muted_text_color,
          }}
        >
          <span style={{ fontWeight: 700, color: theme.primary_color }}>Lưu ý: </span>
          <SlideText path="note" value={element.note} />
        </div>
      )}
    </div>
  );
}

export function DialogueBubbles({
  element,
  ctx,
}: {
  element: DialogueBubblesElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx } = ctx;
  const s = LANGUAGE_SIZES.dialogue;
  const border = theme.border_color || "rgba(148,163,184,0.24)";
  const invertedText = theme.is_dark ? theme.background_color : theme.surface_color;
  const sides = resolveDialogueSides(element.turns);
  const avatarPx = Math.max(16, bodyPx(s.avatarSize));

  return (
    <div
      data-element="dialogue_bubbles"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(LANGUAGE_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      {element.context?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.contextFontSize),
            lineHeight: s.contextLineHeight,
            color: theme.muted_text_color,
            paddingBottom: bodyPx(s.contextPadBottom),
            borderBottom: `1px solid ${border}`,
          }}
        >
          <SlideText path="context" value={element.context} />
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: bodyPx(s.turnGap) }}>
        {element.turns.map((turn, idx) => {
          const side = sides[idx];
          const isLeft = side === "left";
          const initial = [...turn.speaker.trim()][0]?.toUpperCase() || "?";
          const turnOpacity = ctx.getStepProgress
            ? ctx.getStepProgress(idx, element.turns.length)
            : 1;

          return (
            <div
              key={idx}
              data-turn={idx}
              data-side={side}
              style={{
                display: "flex",
                flexDirection: isLeft ? "row" : "row-reverse",
                alignItems: "flex-start",
                gap: bodyPx(s.avatarGap),
                minWidth: 0,
                ...(turnOpacity < 1 ? { opacity: turnOpacity } : {}),
              }}
            >
              <div
                style={{
                  width: avatarPx,
                  height: avatarPx,
                  borderRadius: "50%",
                  flexShrink: 0,
                  boxSizing: "border-box",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: bodyTextPx(s.avatarFontSize),
                  fontWeight: 800,
                  backgroundColor: isLeft ? theme.primary_color : theme.surface_color,
                  color: isLeft ? invertedText : theme.primary_color,
                  border: `${Math.max(2, bodyPx(2))}px solid ${theme.primary_color}`,
                }}
              >
                {initial}
              </div>

              <div
                style={{
                  boxSizing: "border-box",
                  maxWidth: `${Math.round(s.bubbleMaxRatio * 100)}%`,
                  minWidth: 0,
                  backgroundColor: theme.surface_color,
                  border: `1px solid ${border}`,
                  ...(isLeft
                    ? { borderLeft: `${Math.max(3, bodyPx(s.bubbleBorder))}px solid ${theme.primary_color}` }
                    : { borderRight: `${Math.max(3, bodyPx(s.bubbleBorder))}px solid ${theme.accent_color}` }),
                  borderRadius: bodyPx(14),
                  padding: `${bodyPx(s.bubblePadY)}px ${bodyPx(s.bubblePadX)}px`,
                  display: "flex",
                  flexDirection: "column",
                  gap: bodyPx(s.bubbleInnerGap),
                }}
              >
                <div
                  style={{
                    fontSize: bodyTextPx(s.speakerFontSize),
                    fontWeight: 700,
                    lineHeight: s.speakerLineHeight,
                    color: theme.primary_color,
                  }}
                >
                  <SlideText path={`turns.${idx}.speaker`} value={turn.speaker} />
                </div>
                <div
                  style={{
                    fontSize: bodyTextPx(s.textFontSize),
                    lineHeight: s.textLineHeight,
                    color: theme.text_color,
                  }}
                >
                  <SlideText path={`turns.${idx}.text`} value={turn.text} />
                </div>
                {turn.translation?.trim() && (
                  <div
                    style={{
                      fontSize: bodyTextPx(s.transFontSize),
                      lineHeight: s.transLineHeight,
                      color: theme.muted_text_color,
                      fontStyle: "italic",
                    }}
                  >
                    <SlideText path={`turns.${idx}.translation`} value={turn.translation} />
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function ErrorCorrectionPair({
  element,
  ctx,
}: {
  element: ErrorCorrectionPairElement;
  ctx: ElementRenderContext;
}) {
  const { theme, bodyPx, bodyTextPx } = ctx;
  const s = LANGUAGE_SIZES.errorCorrection;
  const border = theme.border_color || "rgba(148,163,184,0.24)";

  return (
    <div
      data-element="error_correction_pair"
      style={{
        boxSizing: "border-box",
        width: "100%",
        backgroundColor: theme.surface_color,
        border: `1px solid ${border}`,
        borderRadius: bodyPx(LANGUAGE_SIZES.radius),
        padding: `${bodyPx(s.padY)}px ${bodyPx(s.padX)}px`,
        display: "flex",
        flexDirection: "column",
        gap: bodyPx(s.sectionGap),
        overflowWrap: "anywhere",
        overflowX: "clip",
      }}
    >
      {element.title?.trim() && (
        <div
          style={{
            fontSize: bodyTextPx(s.titleFontSize),
            fontWeight: 700,
            lineHeight: s.titleLineHeight,
            color: theme.primary_color,
          }}
        >
          <SlideText path="title" value={element.title} />
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: bodyPx(s.pairGap) }}>
        {element.pairs.map((pair, idx) => {
          const diff = diffErrorPair(pair.incorrect, pair.correct);

          return (
            <div
              key={idx}
              style={{
                boxSizing: "border-box",
                backgroundColor: theme.surface_color,
                border: `1px solid ${border}`,
                borderRadius: bodyPx(12),
                padding: `${bodyPx(s.pairPadY)}px ${bodyPx(s.pairPadX)}px`,
                display: "flex",
                flexDirection: "column",
                gap: bodyPx(s.rowGap),
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "baseline",
                  gap: bodyPx(s.markerGap),
                  fontSize: bodyTextPx(s.sentenceFontSize),
                  lineHeight: s.sentenceLineHeight,
                  color: theme.danger_color,
                }}
              >
                <span style={{ width: bodyPx(s.markerWidth), flexShrink: 0, fontWeight: 800 }}>
                  ✗
                </span>
                <span style={{ flex: 1, minWidth: 0 }}>
                  <SlideText path={`pairs.${idx}.incorrect`} value={pair.incorrect}>
                    {diff.prefix}
                    {diff.prefix && (diff.incorrectDiff || diff.suffix) ? " " : ""}
                    {diff.incorrectDiff ? (
                      <s style={{ fontWeight: 700 }}>{diff.incorrectDiff}</s>
                    ) : null}
                    {diff.incorrectDiff && diff.suffix ? " " : ""}
                    {diff.suffix}
                  </SlideText>
                </span>
              </div>

              <div
                style={{
                  display: "flex",
                  alignItems: "baseline",
                  gap: bodyPx(s.markerGap),
                  fontSize: bodyTextPx(s.sentenceFontSize),
                  lineHeight: s.sentenceLineHeight,
                  color: theme.primary_color,
                }}
              >
                <span style={{ width: bodyPx(s.markerWidth), flexShrink: 0, fontWeight: 800 }}>
                  ✓
                </span>
                <span style={{ flex: 1, minWidth: 0 }}>
                  <SlideText path={`pairs.${idx}.correct`} value={pair.correct}>
                    {diff.prefix}
                    {diff.prefix && (diff.correctDiff || diff.suffix) ? " " : ""}
                    {diff.correctDiff ? (
                      <strong style={{ fontWeight: 800 }}>{diff.correctDiff}</strong>
                    ) : null}
                    {diff.correctDiff && diff.suffix ? " " : ""}
                    {diff.suffix}
                  </SlideText>
                </span>
              </div>

              {pair.explanation?.trim() && (
                <div
                  style={{
                    paddingTop: bodyPx(s.explPadTop),
                    borderTop: `1px solid ${border}`,
                    fontSize: bodyTextPx(s.explFontSize),
                    lineHeight: s.explLineHeight,
                    color: theme.muted_text_color,
                  }}
                >
                  <SlideText path={`pairs.${idx}.explanation`} value={pair.explanation} />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
