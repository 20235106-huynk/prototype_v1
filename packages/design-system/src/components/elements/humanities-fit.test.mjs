// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { fitSlide } from "../fit-slide.ts";

const fit = (element, bullets = []) =>
  fitSlide(
    {
      slide_number: 1,
      layout: "bullets",
      title: "Đổi mới",
      bullets,
      left_column: [],
      right_column: [],
      source_citations: [],
      elements: [element],
    },
    { deckTitle: "Lịch sử 12", showCitations: true, showImagePlaceholder: false, reserveSubtitleSpace: false }
  );
const long = "Nền kinh tế chuyển từ kế hoạch hóa tập trung sang cơ chế thị trường ".repeat(8).trim();
const label = long.slice(0, 160);

const CASES = {
  stat_cards: [
    { items: [{ value: "1986", label: "Đổi mới" }, { value: "+8%", label: "Tăng trưởng" }] },
    { items: Array(3).fill({ value: label, label, detail: long, source: label }) },
  ],
  timeline_strip: [
    { milestones: ["1945", "1954", "1975"].map((period) => ({ period, title: "Sự kiện" })) },
    { milestones: Array(8).fill({ period: label, title: label, description: long }) },
  ],
  cause_effect_matrix: [
    { left_title: "Nguyên nhân", right_title: "Hệ quả", rows: [{ left: "Cầu giảm", right: "Giá giảm" }] },
    { left_title: label, right_title: label, rows: Array(6).fill({ left: long, right: long }) },
  ],
  source_quote: [
    { quote: "Không có gì quý hơn độc lập, tự do.", attribution: "Hồ Chí Minh" },
    { quote: `${long}\n`.repeat(8), attribution: label },
  ],
};

for (const [type, [short, big]] of Object.entries(CASES)) {
  test(`${type}: khối ngắn giữ cỡ chữ lớn nhất`, () => {
    const result = fit({ type, ...short }, ["Ý một", "Ý hai"]);
    assert.equal(result.bodyScale, 1);
    assert.equal(result.tooDense, false);
  });
  test(`${type}: khối quá dài bị báo là khó đọc`, () => {
    assert.equal(fit({ type, ...big }).tooDense, true);
  });
}
