"use client";

import React, { useCallback, useRef } from "react";

/** Thời gian tối thiểu giữa hai lần tự lấy lại URL hình khi có hình lỗi. */
const REFRESH_COOLDOWN_MS = 60_000;

/**
 * Trả về hàm renderImage cho ResponsiveSlideViewport.
 * Khi hình không tải được (ví dụ URL hết hạn), gọi refresh để lấy URL mới;
 * bỏ qua nếu đang gọi dở hoặc vừa lấy thành công chưa tới 60 giây.
 */
export function useFreshImages(refresh: () => Promise<void>) {
  const inFlightRef = useRef(false);
  const lastSuccessAtRef = useRef<number | null>(null);
  const refreshRef = useRef(refresh);
  refreshRef.current = refresh;

  const handleError = useCallback(async () => {
    if (inFlightRef.current) return;
    if (
      lastSuccessAtRef.current !== null &&
      Date.now() - lastSuccessAtRef.current < REFRESH_COOLDOWN_MS
    ) {
      return;
    }

    inFlightRef.current = true;
    try {
      await refreshRef.current();
      lastSuccessAtRef.current = Date.now();
    } catch {
      // Gọi lỗi thì không tính là đã lấy để lần lỗi sau còn thử lại được.
    } finally {
      inFlightRef.current = false;
    }
  }, []);

  return useCallback(
    (src: string, alt: string, style: React.CSSProperties) => (
      <img src={src} alt={alt} style={style} onError={handleError} />
    ),
    [handleError]
  );
}
