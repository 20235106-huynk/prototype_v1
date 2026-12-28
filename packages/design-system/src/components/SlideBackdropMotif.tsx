import React from "react";
import type { BackgroundMotif } from "../types/elements";
import type { SlideThemePreset } from "../types/slide";

export interface SlideBackdropMotifProps {
  motif?: BackgroundMotif | string | null;
  theme: SlideThemePreset;
  scale?: number;
}

const VALID_MOTIFS = new Set<BackgroundMotif>([
  "blueprint_grid",
  "terminal_dots",
  "editorial_lines",
  "clean_cards",
]);

/** Lớp họa tiết nền mờ theo môn học, nằm dưới toàn bộ nội dung slide. */
export function SlideBackdropMotif({
  motif,
  theme,
  scale = 1,
}: SlideBackdropMotifProps) {
  if (!motif || motif === "none" || !VALID_MOTIFS.has(motif as BackgroundMotif)) {
    return null;
  }

  const px = (val: number) => Math.round(val * scale);
  const stroke = (val: number) => Math.max(1, Math.round(val * scale));
  // Độ mờ nhẹ theo nền tối/sáng để không làm giảm độ tương phản chữ.
  const opacity = theme.is_dark ? 0.08 : 0.06;

  const baseStyle: React.CSSProperties = {
    position: "absolute",
    inset: 0,
    zIndex: -1,
    pointerEvents: "none",
    overflow: "hidden",
    opacity,
  };

  if (motif === "blueprint_grid") {
    const cell = Math.max(12, px(32));
    const major = cell * 5;
    const thin = stroke(1);
    const thick = stroke(2);
    const color = theme.primary_color;

    return (
      <div
        data-motif="blueprint_grid"
        aria-hidden="true"
        style={{
          ...baseStyle,
          backgroundImage: [
            `linear-gradient(to right, ${color} ${thick}px, transparent ${thick}px)`,
            `linear-gradient(to bottom, ${color} ${thick}px, transparent ${thick}px)`,
            `linear-gradient(to right, ${color} ${thin}px, transparent ${thin}px)`,
            `linear-gradient(to bottom, ${color} ${thin}px, transparent ${thin}px)`,
          ].join(", "),
          backgroundSize: [
            `${major}px ${major}px`,
            `${major}px ${major}px`,
            `${cell}px ${cell}px`,
            `${cell}px ${cell}px`,
          ].join(", "),
        }}
      />
    );
  }

  if (motif === "terminal_dots") {
    const step = Math.max(10, px(28));
    // Chấm nhỏ hơn 3px thì ở độ mờ này gần như không thấy.
    const radius = stroke(3);

    return (
      <div
        data-motif="terminal_dots"
        aria-hidden="true"
        style={{
          ...baseStyle,
          backgroundImage: `radial-gradient(circle, ${theme.accent_color} ${radius}px, transparent ${radius}px)`,
          backgroundSize: `${step}px ${step}px`,
        }}
      />
    );
  }

  if (motif === "editorial_lines") {
    const step = Math.max(12, px(40));
    const line = stroke(1);

    return (
      <div
        data-motif="editorial_lines"
        aria-hidden="true"
        style={{
          ...baseStyle,
          backgroundImage: `linear-gradient(to bottom, ${theme.muted_text_color} ${line}px, transparent ${line}px)`,
          backgroundSize: `100% ${step}px`,
        }}
      />
    );
  }

  // clean_cards: các mảng bo góc lớn ở rìa khung, bị khung slide cắt phần tràn.
  return (
    <div data-motif="clean_cards" aria-hidden="true" style={baseStyle}>
      <div
        style={{
          position: "absolute",
          top: px(-120),
          right: px(-90),
          width: px(520),
          height: px(380),
          borderRadius: px(48),
          backgroundColor: theme.primary_color,
          transform: "rotate(-8deg)",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: px(-150),
          left: px(-110),
          width: px(560),
          height: px(400),
          borderRadius: px(56),
          backgroundColor: theme.accent_color,
          transform: "rotate(6deg)",
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: px(70),
          right: px(-140),
          width: px(300),
          height: px(240),
          borderRadius: px(36),
          border: `${stroke(3)}px solid ${theme.primary_color}`,
          transform: "rotate(-12deg)",
        }}
      />
    </div>
  );
}
