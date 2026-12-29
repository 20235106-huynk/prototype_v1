/** Ô chọn có duyệt dàn ý trước khi soạn slide không, kèm việc sẽ xảy ra và phí khi bấm Tạo slide. */
import React from "react";
import { CheckboxField } from "@/ui";

export function ReviewOutlineChoice({
  checked,
  onChange,
  outlineCost = null,
  slidesCost = null,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  /** Lượt miễn phí còn lại hoặc số credit để viết dàn ý. Chưa biết thì bỏ qua. */
  outlineCost?: string | null;
  slidesCost?: number | null;
}) {
  const slidesNote = slidesCost === null ? "" : ` (${slidesCost} credit)`;

  return (
    <div className="min-w-0 space-y-1">
      <CheckboxField
        checked={checked}
        onChange={onChange}
        label="Duyệt dàn ý trước khi soạn slide"
      />
      <p className="text-xs text-fg-muted">
        {checked
          ? `AI viết dàn ý${outlineCost ? ` (${outlineCost})` : ""}, bạn sửa và duyệt rồi mới soạn slide${slidesNote}.`
          : `AI viết dàn ý rồi soạn slide luôn${slidesNote}.`}
      </p>
    </div>
  );
}
