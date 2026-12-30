"use client";

/** Ảnh xem trước của một trang tài liệu. Ảnh phải tải kèm đăng nhập nên dùng object URL. */
import React, { useEffect, useState } from "react";
import { errorMessage, getPagePreview } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/** Chờ gõ xong số trang rồi mới tải ảnh. */
const TYPING_DELAY_MS = 250;

export function PagePreview({
  materialId,
  page,
  label,
  fit = false,
}: {
  materialId: string;
  page: number;
  label?: string;
  /** Vừa khít chiều cao khung giữa mà không làm trang bị cuộn. */
  fit?: boolean;
}) {
  const { token } = useAuth();
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    setUrl("");
    setError("");
    const timer = setTimeout(() => {
      getPagePreview(token, materialId, page)
        .then((blob) => {
          if (!active) return;
          objectUrl = URL.createObjectURL(blob);
          setUrl(objectUrl);
        })
        .catch((err) => {
          if (active) setError(errorMessage(err));
        });
    }, TYPING_DELAY_MS);
    return () => {
      active = false;
      clearTimeout(timer);
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [token, materialId, page]);

  if (fit) {
    return (
      <div className="flex h-full min-h-0 w-full items-center justify-center">
        {url ? (
          <img
            src={url}
            alt={`Trang ${page} của tài liệu`}
            className="max-h-full max-w-full rounded-lg border border-border bg-surface object-contain shadow-card"
          />
        ) : (
          <div className="flex aspect-[3/4] max-h-full max-w-full items-center justify-center rounded-lg border border-border bg-surface px-4 text-center text-sm text-fg-muted shadow-card">
            {error || `Đang tải trang ${page}...`}
          </div>
        )}
      </div>
    );
  }

  return (
    <figure className="space-y-1">
      {label && (
        <figcaption className="text-sm font-medium">
          {label} (trang {page})
        </figcaption>
      )}
      {url ? (
        <img
          src={url}
          alt={`Trang ${page} của tài liệu`}
          className="w-full max-w-60 rounded-lg border border-border"
        />
      ) : (
        <p className="text-sm text-fg-muted">{error || "Đang tải ảnh trang..."}</p>
      )}
    </figure>
  );
}
