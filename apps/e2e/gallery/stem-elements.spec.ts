/** Bốn khối Toán – Lý – Hóa – Kỹ thuật không tràn khung (PR-DS-04). */
import { expect, test } from "@playwright/test";
import { loadRenderSlide } from "./build";
import { expectContentFits, openSlide } from "./page";
import { STEM_ELEMENTS } from "./stem-elements";

const IMAGE =
  "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='800' height='600'/>";
const bullets = ["Nêu được điều kiện áp dụng", "Vận dụng vào bài toán thực tế"];

for (const [theme, width] of [["stem_blueprint", 1920], ["modern_light", 1280]] as const) {
  const deck = { theme: { name: theme }, background_motif: "blueprint_grid" };
  for (const [type, { short, long }] of Object.entries(STEM_ELEMENTS)) {
    const cases = {
      short: { elements: [short], bullets },
      long: { elements: [long], bullets },
      "long-image": {
        layout: "image_split",
        elements: [long],
        image_url: IMAGE,
      },
    };
    for (const [name, slide] of Object.entries(cases)) {
      test(`${type} ${name} ${theme} ${width}`, async ({ page }) => {
        const renderSlide = await loadRenderSlide();
        const markup = renderSlide({ slide, deck, width });
        await expectContentFits(await openSlide(page, `${type}-${name}-${width}`, markup));
      });
    }
  }
  test(`nhãn bước dài cạnh công thức dài ${theme} ${width}`, async ({ page }) => {
    const renderSlide = await loadRenderSlide();
    const expression = Array(16).fill("x + y").join(" + ");
    const step = { label: "Trường hợp đặc biệt", expression, is_latex: true };
    const markup = renderSlide({
      slide: { layout: "image_split", elements: [{ type: "step_derivation", steps: [step, step] }], image_url: IMAGE },
      deck,
      width,
    });
    await expectContentFits(await openSlide(page, `step-label-${width}`, markup));
  });
  test(`bốn khối trên một slide ${theme} ${width}`, async ({ page }) => {
    const renderSlide = await loadRenderSlide();
    const elements = Object.values(STEM_ELEMENTS).map((element) => element.short);
    const markup = renderSlide({ slide: { elements }, deck, width });
    await expectContentFits(await openSlide(page, `stem-all-${width}`, markup));
  });
}
