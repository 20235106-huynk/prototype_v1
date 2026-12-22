/** Bốn bước của một bài giảng. Bước chưa tới thì khóa và ghi lý do. */
import React from "react";
import type { LectureStatus } from "@lecture/design-system";
import { Button } from "@/ui";

export type Step = "prepare" | "outline" | "slides" | "send";

const STEPS: { id: Step; label: string; needsSlides: boolean }[] = [
  { id: "prepare", label: "1. Chuẩn bị", needsSlides: false },
  { id: "outline", label: "2. Dàn ý", needsSlides: false },
  { id: "slides", label: "3. Slide", needsSlides: true },
  { id: "send", label: "4. Gửi học sinh", needsSlides: true },
];

export function defaultStep(status: LectureStatus): Step {
  return status === "slides_ready" ? "slides" : "outline";
}

export function StepNav({
  status,
  current,
  onSelect,
}: {
  status: LectureStatus;
  current: Step;
  onSelect: (step: Step) => void;
}) {
  return (
    <nav className="flex flex-wrap items-start gap-2">
      {STEPS.map((step) => {
        const locked = step.needsSlides && status !== "slides_ready";
        return (
          <div key={step.id} className="space-y-1">
            <Button
              type="button"
              variant={step.id === current ? "primary" : "secondary"}
              aria-current={step.id === current ? "step" : undefined}
              disabled={locked}
              onClick={() => onSelect(step.id)}
            >
              {step.label}
            </Button>
            {locked && <p className="text-xs text-fg-muted">Cần soạn slide trước</p>}
          </div>
        );
      })}
    </nav>
  );
}
