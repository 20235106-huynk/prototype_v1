/** Bốn khối Kinh tế – Xã hội – Luật – Sử không tràn khung và đủ tương phản (PR-DS-06). */
import { test } from "@playwright/test";
import { loadRenderSlide } from "./build";
import { testElementsFit } from "./element-cases";
import { HUMANITIES_ELEMENTS } from "./humanities-elements";
import { expectContentFits, expectReadable, openSlide } from "./page";

testElementsFit(HUMANITIES_ELEMENTS, "editorial_lines");

for (const name of ["modern_light", "minimal_slate"]) {
  for (const [type, { long }] of Object.entries(HUMANITIES_ELEMENTS)) {
    test(`${type} đủ tương phản trên ${name}`, async ({ page }) => {
      const renderSlide = await loadRenderSlide();
      const markup = renderSlide({ slide: { elements: [long] }, deck: { theme: { name } } });
      const slide = await openSlide(page, `${type}-${name}`, markup);
      await expectContentFits(slide);
      await expectReadable(slide);
    });
  }
}
