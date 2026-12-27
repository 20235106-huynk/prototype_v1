"use client";

/** Nút "Thử lại"; máy chủ bảo chờ thì đếm ngược xong mới bấm được. */
import React, { useEffect, useState } from "react";
import { Button } from "./Button";

export function RetryButton({
  waitSeconds = 0,
  onClick,
}: {
  waitSeconds?: number;
  onClick: () => void;
}) {
  const [left, setLeft] = useState(waitSeconds);

  useEffect(() => {
    if (left <= 0) return;
    const timer = setTimeout(() => setLeft(left - 1), 1000);
    return () => clearTimeout(timer);
  }, [left]);

  return (
    <Button
      type="button"
      variant="secondary"
      className="mt-2 min-h-11"
      disabled={left > 0}
      onClick={onClick}
    >
      {left > 0 ? `Thử lại sau ${left} giây` : "Thử lại"}
    </Button>
  );
}
