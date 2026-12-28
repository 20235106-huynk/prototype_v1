/** Thử cả hệ thống bằng trình duyệt thật. Cần hệ thống đang chạy, xem README.md. */
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "tests",
  outputDir: "results",
  // Các bước nối tiếp nhau trên cùng một bài, chạy lại giữa chừng không có nghĩa.
  workers: 1,
  retries: 0,
  // Bài thử gồm cả một lần dựng video.
  timeout: 30 * 60_000,
  expect: { timeout: 20_000 },
  reporter: [["list"], ["html", { open: "never", outputFolder: "report" }]],
  use: {
    ...devices["Desktop Chrome"],
    baseURL: process.env.E2E_WEB_URL ?? "http://localhost:3000",
    // Bản Chromium của Playwright không có bộ giải mã H.264 để phát MP4, nên dùng Chrome thật.
    channel: "chrome",
    viewport: { width: 1440, height: 900 },
    locale: "vi-VN",
    actionTimeout: 20_000,
    trace: "retain-on-failure",
  },
});
