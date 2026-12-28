/** Họa tiết nền trên nền tối và nền sáng (PR-DS-03). */
import { expect, test } from "@playwright/test";
import { loadRenderSlide } from "./build";
import { openSlide } from "./page";

const MOTIFS = ["blueprint_grid", "terminal_dots", "editorial_lines", "clean_cards"];
const SLIDE = {
  subtitle: "Mối liên hệ giữa lực, khối lượng và gia tốc",
  bullets: [
    "Gia tốc của vật cùng hướng với hợp lực tác dụng lên vật",
    "Độ lớn gia tốc tỉ lệ thuận với hợp lực, tỉ lệ nghịch với khối lượng",
    "Đơn vị của lực là niutơn, kí hiệu N",
  ],
  callout: "Hợp lực bằng không thì vật giữ nguyên trạng thái chuyển động",
};

for (const theme of ["stem_blueprint", "modern_light"]) {
  for (const width of [1920, 1280]) {
    test(`họa tiết trên nền ${theme}, rộng ${width}`, async ({ page }) => {
      const renderSlide = await loadRenderSlide();
      const deck = { theme: { name: theme } };
      const plain = await openSlide(
        page,
        `${theme}-${width}-none`,
        renderSlide({ slide: SLIDE, deck, width })
      );
      const plainImage = await plain.screenshot();

      for (const motif of MOTIFS) {
        const slide = await openSlide(
          page,
          `${theme}-${width}-${motif}`,
          renderSlide({ slide: SLIDE, deck: { ...deck, background_motif: motif }, width })
        );
        // Lớp nền phải thật sự hiện ra, phủ kín khung.
        expect((await slide.screenshot()).equals(plainImage), motif).toBe(false);
        const layer = slide.locator("[data-motif]");
        expect(await layer.boundingBox()).toEqual(await slide.boundingBox());

        // Bật bắt chuột rồi hỏi trình duyệt cái gì nằm trên cùng ở chỗ có chữ.
        await layer.evaluate((element) => (element.style.pointerEvents = "auto"));
        for (const text of [slide.locator("h1"), slide.getByText("niutơn")]) {
          const covered = await text.evaluate((element) => {
            const box = element.getBoundingClientRect();
            const top = document.elementFromPoint(box.x + box.width / 4, box.y + box.height / 2);
            return !element.contains(top);
          });
          expect(covered, `${motif} đè lên chữ`).toBe(false);
        }
      }
    });
  }
}
