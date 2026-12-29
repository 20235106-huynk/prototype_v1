/** Khuôn test trình duyệt dùng chung: mỗi khối một bản ngắn, dài và dài cạnh hình, ở hai cỡ khung. */
import { test } from "@playwright/test";
import { loadRenderSlide } from "./build";
import { expectContentFits, expectReadable, openSlide } from "./page";

export const IMAGE =
  "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='800' height='600'/>";
export const FRAMES = [
  ["stem_blueprint", 1920],
  ["modern_light", 1280],
] as const;

export function testElementsFit(
  samples: Record<string, { short: object; long: object }>,
  motif: string
) {
  const bullets = ["Nêu được điều kiện áp dụng", "Vận dụng vào bài toán thực tế"];
  for (const [theme, width] of FRAMES) {
    const deck = { theme: { name: theme }, background_motif: motif };
    for (const [type, { short, long }] of Object.entries(samples)) {
      const cases = {
        short: { elements: [short], bullets },
        long: { elements: [long], bullets },
        "long-image": { layout: "image_split", elements: [long], image_url: IMAGE },
      };
      for (const [name, slide] of Object.entries(cases)) {
        test(`${type} ${name} ${theme} ${width}`, async ({ page }) => {
          const renderSlide = await loadRenderSlide();
          const markup = renderSlide({ slide, deck, width });
          await expectContentFits(await openSlide(page, `${type}-${name}-${width}`, markup));
        });
      }
    }
  }
}

/** Hai bảng màu sáng dễ thiếu tương phản nhất. */
export function testElementsReadable(samples: Record<string, { long: object }>) {
  for (const name of ["modern_light", "minimal_slate"]) {
    for (const [type, { long }] of Object.entries(samples)) {
      test(`${type} đủ tương phản trên ${name}`, async ({ page }) => {
        const renderSlide = await loadRenderSlide();
        const markup = renderSlide({ slide: { elements: [long] }, deck: { theme: { name } } });
        const slide = await openSlide(page, `${type}-${name}`, markup);
        await expectContentFits(slide);
        await expectReadable(slide);
      });
    }
  }
}
