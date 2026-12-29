import React from "react";

const SIDE =
  "min-w-0 bg-surface p-3 lg:sticky lg:top-[61px] lg:h-[calc(100dvh-61px)] lg:overflow-y-auto";

// Màn hình hẹp: phần chỉnh là ngăn kéo tự phủ màn hình, nên cột này không có lề riêng.
const SETTINGS =
  "min-w-0 bg-surface lg:sticky lg:top-[61px] lg:h-[calc(100dvh-61px)] lg:overflow-y-auto lg:p-4";

/**
 * Khung ba cột chung của màn hình Slide và Video: danh sách, nội dung, phần chỉnh.
 * Hai cột bên đứng yên dưới thanh trên cùng (cao 61px) khi cuộn cột giữa. Màn hình hẹp thì xếp dọc.
 */
export function EditorColumns({
  list,
  settings,
  children,
}: {
  list: React.ReactNode;
  settings: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="grid border-t border-border lg:grid-cols-[13rem_minmax(0,1fr)_20rem] lg:border-t-0 xl:grid-cols-[13rem_minmax(0,1fr)_22rem]">
      <aside className={`${SIDE} border-b border-border lg:border-b-0 lg:border-r`}>{list}</aside>
      <div className="min-w-0 space-y-3 p-4">{children}</div>
      <aside className={`${SETTINGS} lg:border-l lg:border-border`}>{settings}</aside>
    </div>
  );
}
