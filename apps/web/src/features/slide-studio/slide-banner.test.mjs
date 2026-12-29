// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
// Test nghiệm thu, người viết code không sửa file này.
import assert from "node:assert/strict";
import test from "node:test";
import { resolveSlideBanner } from "./slide-banner.ts";

const calm = {
  hasConflict: false,
  saveError: null,
  actionError: null,
  deckLocked: false,
  slideLocked: false,
  hiddenParts: false,
  needsReview: false,
  tooDense: false,
  slidesOutdated: false,
  missingOutputs: [],
  dismissed: new Set(),
};
const kind = (fields) => resolveSlideBanner({ ...calm, ...fields })?.kind ?? null;

/** Từ gấp nhất đến ít gấp nhất. */
const ORDER = [
  ["conflict", { hasConflict: true }],
  ["save_error", { saveError: "Mất mạng" }],
  ["action_error", { actionError: "Hết credit" }],
  ["deck_locked", { deckLocked: true }],
  ["slide_locked", { slideLocked: true }],
  ["hidden_parts", { hiddenParts: true }],
  ["needs_review", { needsReview: true }],
  ["too_dense", { tooDense: true }],
  ["slides_outdated", { slidesOutdated: true }],
  ["missing_outputs", { missingOutputs: ["Điều kiện áp dụng"] }],
];

test("không có gì cần báo thì không hiện", () => {
  assert.equal(resolveSlideBanner(calm), null);
});

test("mỗi lúc chỉ một thông báo, việc gấp hơn đứng trước", () => {
  ORDER.forEach(([name], index) => {
    assert.equal(kind(Object.assign({}, ...ORDER.slice(index).map(([, fields]) => fields))), name);
  });
});

test("lỗi thao tác, phần bị ẩn và hai thông báo về cả bộ slide đóng được, đóng rồi thì tới thông báo sau", () => {
  for (const [name, fields] of ORDER) {
    const banner = resolveSlideBanner({ ...calm, ...fields });
    assert.equal(banner.dismissible, ["action_error", "hidden_parts", "slides_outdated", "missing_outputs"].includes(name), name);
    const closed = { ...fields, dismissed: new Set([name]) };
    assert.equal(kind(closed), banner.dismissible ? null : name);
  }
  assert.equal(
    kind({ slidesOutdated: true, missingOutputs: ["x"], dismissed: new Set(["slides_outdated"]) }),
    "missing_outputs"
  );
});
