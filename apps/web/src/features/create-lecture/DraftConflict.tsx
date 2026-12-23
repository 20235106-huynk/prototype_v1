"use client";

/** Bài nháp bị sửa ở hai nơi (hai tab, hai máy): mời tải bản mới, không làm mất chữ đang gõ. */
import React from "react";
import { Alert, Button } from "@/ui";
import type { Clash } from "./merge-forms";

export function DraftConflict({ busy, onLoadLatest }: { busy: boolean; onLoadLatest: () => void }) {
  return (
    <Alert variant="warning" title="Bài nháp vừa được sửa ở nơi khác">
      <p>
        Phần bạn đang gõ chưa được lưu. Tải bản mới thì những ô bạn vừa sửa vẫn giữ nguyên, các ô
        còn lại lấy theo bản mới.
      </p>
      <Button
        type="button"
        size="sm"
        variant="secondary"
        className="mt-2"
        loading={busy}
        onClick={onLoadLatest}
      >
        Tải bản mới, giữ phần tôi đang sửa
      </Button>
    </Alert>
  );
}

export function ClashNotice({ clashes, onDismiss }: { clashes: Clash[]; onDismiss: () => void }) {
  if (clashes.length === 0) return null;
  return (
    <Alert variant="warning" title="Có ô được sửa ở cả hai nơi">
      <p>Form đang giữ phần của bạn. Nội dung ở bản kia, để bạn chép lại nếu cần:</p>
      <ul className="mt-1 list-disc pl-5">
        {clashes.map(({ label, theirs }) => (
          <li key={label} className="whitespace-pre-wrap">
            {label}: {theirs === null ? "đã chọn khác" : theirs || "để trống"}
          </li>
        ))}
      </ul>
      <Button type="button" size="sm" variant="secondary" className="mt-2" onClick={onDismiss}>
        Đã xem
      </Button>
    </Alert>
  );
}
