import React from "react";

/** Mũi tên SVG ngang (trái sang phải) dùng chung cho sơ đồ luồng, vào/ra và khung nhân quả. */
export function HorizontalArrow({
  color,
  height,
  arrowId,
}: {
  color: string;
  height: number;
  arrowId?: string;
}) {
  return (
    <svg
      data-arrow={arrowId}
      width="100%"
      height={height}
      viewBox="0 0 64 20"
      fill="none"
      aria-hidden="true"
      style={{ display: "block", maxWidth: "100%" }}
    >
      <line x1="2" y1="10" x2="52" y2="10" stroke={color} strokeWidth="2.5" strokeLinecap="round" />
      <polygon points="50,4 62,10 50,16" fill={color} />
    </svg>
  );
}

/** Mũi tên SVG dọc (trên xuống dưới) khi xếp cột hẹp hoặc sơ đồ dọc. */
export function VerticalArrow({
  color,
  height,
  arrowId,
}: {
  color: string;
  height: number;
  arrowId?: string;
}) {
  return (
    <svg
      data-arrow={arrowId}
      width={Math.max(16, Math.round(height * 0.72))}
      height={height}
      viewBox="0 0 20 28"
      fill="none"
      aria-hidden="true"
      style={{ display: "block", flexShrink: 0 }}
    >
      <line x1="10" y1="2" x2="10" y2="18" stroke={color} strokeWidth="2.5" strokeLinecap="round" />
      <polygon points="4,16 10,26 16,16" fill={color} />
    </svg>
  );
}
