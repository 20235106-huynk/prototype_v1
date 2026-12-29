/** Bốn màn hình của một bài giảng. Màn hình chưa mở được thì khóa và ghi rõ lý do. */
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
      <div className="flex w-full gap-0.5 rounded-xl sm:gap-1 bg-surface-muted p-1 sm:w-auto">
        {SCREENS.map((tab) => {
          const active = tab.id === current;
          const [number, name] = tab.label.split(/ (.*)/);
          return (
            <button
              key={tab.id}
              type="button"
              aria-current={active ? "page" : undefined}
              disabled={!screenAccess(lecture, tab.id).allowed}
              onClick={() => onSelect(tab.id)}
              className={`flex-1 cursor-pointer whitespace-nowrap rounded-lg px-1 py-1.5 text-[13px] max-[380px]:text-xs sm:flex-none sm:px-3 sm:text-sm xl:px-4 disabled:cursor-not-allowed disabled:opacity-50 ${
                active
                  ? "bg-surface font-semibold text-fg shadow-sm"
                  : "font-medium text-fg-muted enabled:hover:text-fg"
              }`}
            >
              {/* Màn hình hẹp không đủ chỗ cho số thứ tự. */}
              <span className="hidden sm:inline">{number} </span>
              {name}
            </button>
          );
        })}
      </div>
      {locked?.reason && <p className="text-xs text-fg-muted">{locked.reason}</p>}
    </nav>
  );
}
