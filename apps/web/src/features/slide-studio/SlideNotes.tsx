"use client";

/** Ô ghi chú đứng lớp nằm ngay dưới slide. */
import React from "react";
import { FieldLabel, Textarea } from "@/ui";

export function SlideNotes({
  value,
  disabled,
  onChange,
}: {
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
}): React.JSX.Element {
  return (
    <div className="mx-auto w-full max-w-[60rem] shrink-0">
      <FieldLabel htmlFor="slide-speaker-notes">Ghi chú đứng lớp</FieldLabel>
      <Textarea
        id="slide-speaker-notes"
        rows={2}
        disabled={disabled}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="max-h-[10rem] resize-y"
      />
    </div>
  );
}
