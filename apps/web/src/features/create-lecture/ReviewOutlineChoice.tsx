/** Ô chọn có duyệt dàn ý trước khi soạn slide không. */
import React from "react";
import { CheckboxField } from "@/ui";

export function ReviewOutlineChoice({
  checked,
  onChange,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <CheckboxField
      checked={checked}
      onChange={onChange}
      label="Duyệt dàn ý trước khi soạn slide"
    />
  );
}
