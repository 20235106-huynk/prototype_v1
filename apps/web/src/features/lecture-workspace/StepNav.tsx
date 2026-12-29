/** Ba màn hình của một bài giảng. Màn hình chưa mở được thì khóa và ghi rõ lý do. */
import React from "react";
import type { Lecture } from "@lecture/design-system";
import { Button } from "@/ui";
import { SCREENS, screenAccess, type Screen } from "./screens";

export function StepNav({
  lecture,
  current,
  onSelect,
}: {
  lecture: Pick<Lecture, "status">;
  current: Screen | null;
  onSelect: (screen: Screen) => void;
}) {
  return (
    <nav className="flex flex-wrap items-start gap-2">
      {SCREENS.map((tab) => {
        const access = screenAccess(lecture, tab.id);
        const active = tab.id === current;
        return (
          <div key={tab.id} className="space-y-1">
            <Button
              type="button"
              variant={active ? "primary" : "secondary"}
              aria-current={active ? "page" : undefined}
              disabled={!access.allowed}
              onClick={() => onSelect(tab.id)}
            >
              {tab.label}
            </Button>
            {!access.allowed && access.reason && (
              <p className="text-xs text-fg-muted">{access.reason}</p>
            )}
          </div>
        );
      })}
    </nav>
  );
}
