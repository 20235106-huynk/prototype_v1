"use client";

/** Bài nháp bị sửa ở hai nơi (hai tab, hai máy): giáo viên chọn giữ bản nào. */
import React from "react";
import { Alert, Button } from "@/ui";

export function DraftConflict({
  disabled,
  onUseServerVersion,
  onKeepMine,
}: {
  disabled: boolean;
  onUseServerVersion: () => void;
  onKeepMine: () => void;
}) {
  return (
    <Alert variant="warning" title="Bài nháp vừa được sửa ở nơi khác">
      <p>Phần bạn vừa sửa ở đây chưa được lưu. Bạn chọn giữ một bản:</p>
      <ul className="mt-1 list-disc pl-5">
        <li>Dùng bản mới: mất những gì bạn vừa sửa ở đây.</li>
        <li>Giữ bản của tôi: mất những gì vừa sửa ở nơi khác.</li>
      </ul>
      <div className="mt-2 flex flex-wrap gap-2">
        <Button
          type="button"
          size="sm"
          variant="secondary"
          disabled={disabled}
          onClick={onUseServerVersion}
        >
          Dùng bản mới
        </Button>
        <Button type="button" size="sm" variant="secondary" disabled={disabled} onClick={onKeepMine}>
          Giữ bản của tôi
        </Button>
      </div>
    </Alert>
  );
}
