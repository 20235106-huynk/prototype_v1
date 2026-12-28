/** Mở một slide trong trình duyệt và chụp lại. */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import type { Locator, Page } from "@playwright/test";

const KATEX_CSS = pathToFileURL(join(process.cwd(), "node_modules/katex/dist/katex.min.css"));

/** Trả khung slide (thẻ ngoài cùng của SlideCanvas). */
export async function openSlide(page: Page, name: string, markup: string): Promise<Locator> {
  mkdirSync("results", { recursive: true });
  const file = join(process.cwd(), "results", `${name}.html`);
  writeFileSync(
    file,
    `<!doctype html><html lang="vi"><meta charset="utf-8"><link rel="stylesheet" href="${KATEX_CSS}">` +
      `<body style="margin:0"><div id="slide" style="width:fit-content">${markup}</div></body></html>`
  );
  await page.goto(pathToFileURL(file).href);
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  const slide = page.locator("#slide > div");
  await slide.screenshot({ path: `screenshots/gallery/${name}.png` });
  return slide;
}
