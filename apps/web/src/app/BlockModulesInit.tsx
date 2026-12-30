"use client";

import { installBlockModules } from "@lecture/design-system";
import { BLOCK_MODULES } from "@lecture/subject-packs";

installBlockModules(BLOCK_MODULES);

/** Cài khối của các gói môn lúc khởi động (chạy cả SSR và trình duyệt). */
export function BlockModulesInit(): null {
  return null;
}
