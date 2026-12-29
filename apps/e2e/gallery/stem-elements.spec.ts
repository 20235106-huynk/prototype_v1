/** Bốn khối Toán – Lý – Hóa – Kỹ thuật không tràn khung (PR-DS-04). */
import { test } from "@playwright/test";
import { loadRenderSlide } from "./build";
import { FRAMES, IMAGE, testElementsFit } from "./element-cases";
import { expectContentFits, openSlide } from "./page";
import { STEM_ELEMENTS } from "./stem-elements";

testElementsFit(STEM_ELEMENTS, "blueprint_grid");

for (const [theme, width] of FRAMES) {
  const deck = { theme: { name: theme }, background_motif: "blueprint_grid" };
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
