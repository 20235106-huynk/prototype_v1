/** Mở một slide trong trình duyệt và chụp lại. */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { expect, type Locator, type Page } from "@playwright/test";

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

/** Các khối và ý không tràn khỏi vùng nội dung, chữ không tràn khỏi khối chứa nó. */
export async function expectContentFits(slide: Locator) {
  const problems = await slide.evaluate((frame) => {
    const element = frame.querySelector("[data-element]");
    if (!element) return ["không thấy khối nào"];
    // Khung slide > vùng nội dung > cột chữ.
    const stage = [...frame.children].find((child) => child.contains(element))!;
    const column = [...stage.children].find((child) => child.contains(element))!;
    const outer = stage.getBoundingClientRect();
    const inner = column.getBoundingClientRect();
    const found: string[] = [];
    if (inner.top < outer.top - 2 || inner.bottom > outer.bottom + 2) {
      found.push(`cao ${Math.round(inner.height)}px, chỗ chỉ có ${Math.round(outer.height)}px`);
    }
    for (const child of column.querySelectorAll<HTMLElement>("*")) {
      const box = child.getBoundingClientRect();
      // KaTeX có phần tử ẩn rộng hơn chữ nhìn thấy.
      if (child.closest(".katex-mathml, .katex .vlist-t, .katex svg")) continue;
      if (box.width > 0 && box.right > inner.right + 2) {
        found.push(`tràn ngang: ${child.textContent?.slice(0, 40)}`);
      }
    }
    for (const part of column.querySelectorAll(".katex-html .base")) {
      const frame = part.closest('[style*="overflow-x"]');
      if (!frame) continue;
      if (part.getBoundingClientRect().right > frame.getBoundingClientRect().right + 2) {
        found.push(`công thức bị cắt: ${part.textContent?.slice(0, 40)}`);
      }
    }
    return found;
  });
  expect(problems).toEqual([]);
}

/** Chữ trong khối đủ tương phản với nền: 4,5 lần, riêng chữ lớn hoặc đậm vừa là 3 lần (WCAG AA). */
export async function expectReadable(slide: Locator) {
  const weak = await slide.evaluate((frame) => {
    const parse = (color: string) => color.match(/[\d.]+/g)!.map(Number);
    const luminance = ([r, g, b]: number[]) => {
      const [x, y, z] = [r, g, b].map((value) => {
        const c = value / 255;
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * x + 0.7152 * y + 0.0722 * z;
    };
    const found: string[] = [];
    for (const node of frame.querySelectorAll<HTMLElement>("[data-element], [data-element] *")) {
      const ownText = [...node.childNodes].some((child) => child.nodeType === 3 && child.textContent?.trim());
      if (!ownText || node.closest("[aria-hidden=true]")) continue;
      let parent: HTMLElement | null = node;
      let background = [255, 255, 255];
      while (parent) {
        const [r, g, b, alpha = 1] = parse(getComputedStyle(parent).backgroundColor);
        if (alpha === 1) {
          background = [r, g, b];
          break;
        }
        parent = parent.parentElement;
      }
      const style = getComputedStyle(node);
      const [light, dark] = [luminance(parse(style.color)), luminance(background)].sort((a, b) => b - a);
      const ratio = (light + 0.05) / (dark + 0.05);
      const size = parseFloat(style.fontSize);
      const large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700);
      if (ratio < (large ? 3 : 4.5)) {
        found.push(`${ratio.toFixed(2)}: ${node.textContent?.trim().slice(0, 40)}`);
      }
    }
    return found;
  });
  expect(weak).toEqual([]);
}
