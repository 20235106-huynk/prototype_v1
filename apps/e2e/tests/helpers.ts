/** Hàm dùng chung cho bài thử trình duyệt. */
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { expect, type Locator, type Page } from "@playwright/test";

let shotCount = 0;

/** Chụp cả trang, đánh số theo thứ tự để xem lại như một cuốn truyện tranh. */
export async function shot(page: Page, name: string) {
  shotCount += 1;
  const file = `screenshots/${String(shotCount).padStart(2, "0")}-${name}.png`;
  await page.screenshot({ path: file, fullPage: true });
}

/** Chờ kết quả của một lần AI chạy. Lần chạy báo lỗi thì dừng ngay, không chờ hết giờ. */
export async function waitForRun(page: Page, result: Locator, timeout: number) {
  const failed = page.getByText("Lần làm gần nhất bị lỗi");
  await expect(result.or(failed).first()).toBeVisible({ timeout });
  await expect(failed).toBeHidden();
}

/** Các file của một bài giảng còn nằm trong MinIO, tính cả hai kho. */
export function storedFiles(lectureId: string): string[] {
  const script =
    'mc alias set e2e http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && ' +
    "mc ls --recursive e2e/lecture-private && mc ls --recursive e2e/lecture-assets";
  const output = execFileSync("docker", ["compose", "exec", "-T", "minio", "sh", "-c", script], {
    cwd: "../..",
    encoding: "utf8",
  });
  // Video nằm ở thư mục băm từ ID bài, cách tính ở apps/api/app/domains/lectures/video_files.py.
  const idBytes = Buffer.from(lectureId.replaceAll("-", ""), "hex");
  const videoFolder = createHash("sha256").update(idBytes).digest("hex").slice(0, 32);
  return output
    .split("\n")
    .filter((line) => line.includes(lectureId) || line.includes(videoFolder));
}

/** Trang không được rộng hơn màn hình, nếu không điện thoại phải kéo ngang. */
export async function expectNoSidewaysScroll(page: Page) {
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth
  );
  expect(extra).toBeLessThanOrEqual(0);
}

/**
 * AI giả lập chưa soạn khối chuyên môn, nên chèn một câu trắc nghiệm vào slide 2 lúc trang tải bài.
 * Dữ liệu trên máy chủ không đổi. Trả hàm để thôi chèn.
 */
export async function addQuizToSlide2(page: Page, lectureId: string) {
  const url = new RegExp(`/lectures/${lectureId}$`);
  await page.route(url, async (route) => {
    if (route.request().method() !== "GET" || route.request().resourceType() !== "fetch") {
      return route.continue();
    }
    const response = await route.fetch();
    if (!response.headers()["content-type"]?.includes("json")) return route.fulfill({ response });
    const lecture = await response.json();
    Object.assign(lecture.deck.slides[1], {
      layout: "bullets",
      elements: [
        {
          type: "mini_quiz",
          question: "Đỉnh của parabol $y = x^2 - 2x - 3$ nằm ở đâu?",
          options: ["$(0; -3)$", "$(1; -4)$", "$(2; -3)$"],
          correct_index: 1,
          explanation: "$x = -b / 2a = 1$",
        },
      ],
    });
    return route.fulfill({ response, json: lecture });
  });
  return () => page.unroute(url);
}
