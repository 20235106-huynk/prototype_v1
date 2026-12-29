import React from "react";

const LIST = "min-w-0 border-b border-border bg-surface p-3 lg:border-b-0 lg:border-r";

// Màn hình hẹp: phần chỉnh là ngăn kéo tự phủ màn hình, nên cột này không có lề riêng.
const SETTINGS = "min-w-0 bg-surface lg:border-l lg:border-border lg:p-4";

// Thanh trên cùng cao 61px từ cỡ lg.
const STICKY_SIDE = "lg:sticky lg:top-[61px] lg:h-[calc(100dvh-61px)] lg:overflow-y-auto";
const FITTED_SIDE = "lg:min-h-0 lg:overflow-y-auto";

/**
 * Khung ba cột chung của màn hình Slide và Lời đọc: danh sách, nội dung, phần chỉnh.
 * Mặc định trang cuộn theo cột giữa, hai cột bên đứng yên. `fit` thì từ cỡ lg khung lấp vừa phần
 * còn lại của cửa sổ và trang không cuộn (thẻ cha phải là cột flex có chiều cao cố định).
 * Màn hình hẹp thì xếp dọc.
 */
export function EditorColumns({
  list,
  settings,
  fit = false,
  children,
}: {
  list: React.ReactNode;
  settings: React.ReactNode;
  fit?: boolean;
  children: React.ReactNode;
}) {
  const side = fit ? FITTED_SIDE : STICKY_SIDE;

  return (
    <div
      className={`grid lg:grid-cols-[13rem_minmax(0,1fr)_18rem] xl:grid-cols-[13rem_minmax(0,1fr)_22rem] ${
        fit ? "lg:min-h-0 lg:flex-1 lg:grid-rows-[minmax(0,1fr)]" : ""
      }`}
    >
      <aside className={`${LIST} ${side}`}>{list}</aside>
      <div
        className={`flex min-w-0 flex-col gap-3 p-3 sm:p-4 ${
          fit ? "lg:min-h-0 lg:overflow-y-auto" : ""
        }`}
      >
        {children}
      </div>
      <aside className={`${SETTINGS} ${side}`}>{settings}</aside>
    </div>
  );
}
