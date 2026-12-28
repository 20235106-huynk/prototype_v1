/** Chụp từng kiểu slide để xem bằng mắt và bắt lỗi tràn khung. Không cần dựng hệ thống. */
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "gallery",
  testMatch: "*.spec.ts",
  outputDir: "results",
  workers: 1,
  reporter: [["list"]],
  use: { channel: "chrome", viewport: { width: 1920, height: 1080 } },
});
