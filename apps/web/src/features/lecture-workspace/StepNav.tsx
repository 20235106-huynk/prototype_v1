/** Ba màn hình của một bài giảng. Màn hình chưa mở được thì khóa và ghi rõ lý do. */
import React from "react";
import type { Lecture } from "@lecture/design-system";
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
  const locked = SCREENS.map((tab) => screenAccess(lecture, tab.id)).find((a) => !a.allowed);

  return (
    <nav aria-label="Các màn hình của bài" className="flex flex-wrap items-center gap-2">
      <div className="flex gap-1 rounded-xl bg-surface-muted p-1">
        {SCREENS.map((tab) => {
          const active = tab.id === current;
          return (
            <button
              key={tab.id}
              type="button"
              aria-current={active ? "page" : undefined}
              disabled={!screenAccess(lecture, tab.id).allowed}
              onClick={() => onSelect(tab.id)}
              className={`cursor-pointer rounded-lg px-4 py-1.5 text-sm disabled:cursor-not-allowed disabled:opacity-50 ${
                active
                  ? "bg-surface font-semibold text-fg shadow-sm"
                  : "font-medium text-fg-muted enabled:hover:text-fg"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>
      {locked?.reason && <p className="text-xs text-fg-muted">{locked.reason}</p>}
    </nav>
  );
}
