// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  blockModule,
  defineBlock,
  installBlockModules,
  installedBlockModules,
} from "./blocks.ts";
import {
  collectPackText,
  packElementLines,
  packElementModuleHeight,
} from "../components/elements/pack-block.ts";
import {
  elementsHeight,
  packFallbackHeight,
  shownElements,
} from "../components/elements/element-fit.ts";
import { fitSlide } from "../components/fit-slide.ts";

function makeModule(overrides = {}) {
  return defineBlock({
    type: "music.staff",
    label: "Khuông nhạc",
    description: "Vẽ nốt nhạc trên khuông",
    create: () => ({ type: "music.staff", title: "Gam Đô trưởng", notes: ["C4", "D4"] }),
    accepts: (el) => el.type === "music.staff" && Array.isArray(el.notes),
    Canvas: () => null,
    height: () => 240,
    text: (el) => [String(el.title ?? ""), ...el.notes.map(String)].filter(Boolean),
    ...overrides,
  });
}

test.afterEach(() => {
  installBlockModules([]);
});

test("cài module, tra theo type và thay danh sách khi cài lại", () => {
  const staff = makeModule();
  const chord = makeModule({ type: "music.chord", label: "Hợp âm" });

  installBlockModules([staff, chord]);
  assert.equal(blockModule("music.staff"), staff);
  assert.equal(blockModule("music.chord"), chord);
  assert.equal(blockModule("music.missing"), undefined);
  assert.deepEqual(
    installedBlockModules().map((m) => m.type),
    ["music.staff", "music.chord"]
  );

  installBlockModules([chord]);
  assert.equal(blockModule("music.staff"), undefined);
  assert.deepEqual(
    installedBlockModules().map((m) => m.type),
    ["music.chord"]
  );
});

test("cài hai module trùng tên thì báo lỗi và giữ nguyên danh sách cũ", () => {
  const existing = makeModule({ type: "chem.bond" });
  installBlockModules([existing]);

  assert.throws(
    () => installBlockModules([makeModule({ type: "music.staff" }), makeModule({ type: "music.staff" })]),
    /cùng tên/
  );
  assert.equal(blockModule("chem.bond"), existing);
  assert.equal(installedBlockModules().length, 1);
});

test("gom chữ từ dữ liệu thô: bỏ type, bỏ boolean/null, ghép từng mục mảng đối tượng", () => {
  const el = {
    type: "music.staff",
    title: "  Gam Đô trưởng ",
    tempo: 120,
    active: true,
    note: null,
    notes: [
      { pitch: "C4", label: "Đô" },
      { pitch: "E4", label: "Mi" },
    ],
  };
  assert.deepEqual(collectPackText(el), ["Gam Đô trưởng", "120", "C4 · Đô", "E4 · Mi"]);
});

test("packElementLines ưu tiên module.text và rơi về gom chữ khi thiếu module, sai dạng hoặc lỗi", () => {
  const valid = { type: "music.staff", title: "Âm giai", notes: ["C4", "G4"] };
  const invalid = { type: "music.staff", title: "Dữ liệu cũ", raw: "C4-G4" };

  // Chưa cài module: gom từ dữ liệu thô.
  assert.deepEqual(packElementLines(valid), ["Âm giai", "C4", "G4"]);

  // Đã cài và đúng dạng: dùng module.text.
  installBlockModules([makeModule({ text: () => ["Dòng riêng từ module"] })]);
  assert.deepEqual(packElementLines(valid), ["Dòng riêng từ module"]);

  // Sai dạng (accepts trả false): gom từ dữ liệu thô.
  assert.deepEqual(packElementLines(invalid), ["Dữ liệu cũ", "C4-G4"]);

  // module.text ném lỗi: gom từ dữ liệu thô, không văng lỗi.
  installBlockModules([
    makeModule({
      text: () => {
        throw new Error("hỏng");
      },
    }),
  ]);
  assert.deepEqual(packElementLines(valid), ["Âm giai", "C4", "G4"]);

  // module.accepts ném lỗi: gom từ dữ liệu thô.
  installBlockModules([
    makeModule({
      accepts: () => {
        throw new Error("lỗi accepts");
      },
    }),
  ]);
  assert.deepEqual(packElementLines(valid), ["Âm giai", "C4", "G4"]);
});

test("chiều cao dùng module.height khi hợp lệ và dùng chiều cao dự phòng khi thiếu hoặc lỗi", () => {
  const el = { type: "music.staff", title: "Gam Đô trưởng", notes: ["C4", "D4", "E4"] };
  const width = 1200;

  // Chưa cài module: dùng chiều cao thẻ chữ dự phòng.
  const fallback = packFallbackHeight(el, width, 1);
  assert.ok(fallback > 0);
  assert.equal(elementsHeight([el], width, 1), fallback);
  assert.equal(packElementModuleHeight(el, width), null);

  // Đã cài module: dùng module.height * scale.
  installBlockModules([makeModule({ height: () => 300 })]);
  assert.equal(packElementModuleHeight(el, width), 300);
  assert.equal(elementsHeight([el], width, 1), 300);
  assert.equal(elementsHeight([el], width, 0.5), 150);

  // module.height ném lỗi hoặc trả số không hợp lệ: rơi về chiều cao dự phòng.
  installBlockModules([
    makeModule({
      height: () => {
        throw new Error("lỗi đo");
      },
    }),
  ]);
  assert.equal(elementsHeight([el], width, 1), fallback);

  installBlockModules([makeModule({ height: () => Number.NaN })]);
  assert.equal(elementsHeight([el], width, 1), fallback);

  installBlockModules([makeModule({ height: () => -10 })]);
  assert.equal(elementsHeight([el], width, 1), fallback);
});

test("shownElements và fitSlide nhận khối gói môn và thu cỡ chữ khi quá cao", () => {
  const packEl = { type: "music.staff", title: "Bản nhạc", notes: ["C4"] };
  const slide = {
    slide_number: 1,
    layout: "bullets",
    title: "Âm nhạc",
    bullets: ["Nghe mẫu"],
    left_column: [],
    right_column: [],
    source_citations: [],
    elements: [packEl],
  };

  assert.equal(shownElements(slide).length, 1);
  assert.equal(shownElements({ ...slide, layout: "title" }).length, 0);

  installBlockModules([makeModule({ height: () => 1400 })]);
  const fitted = fitSlide(slide, {
    deckTitle: "Âm nhạc 6",
    showCitations: false,
    showImagePlaceholder: false,
    reserveSubtitleSpace: false,
  });
  assert.ok(fitted.bodyScale < 0.85, String(fitted.bodyScale));
  assert.equal(fitted.tooDense, true);
});
