// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { packBlocksFor } from "./pack-blocks.ts";

const INSTALLED = ["literature.annotated_excerpt", "literature.checklist", "chemistry.equation"];

test("chỉ hiện khối của môn đang dạy", () => {
  assert.deepEqual(packBlocksFor(INSTALLED, "literature", []), INSTALLED.slice(0, 2));
  assert.deepEqual(packBlocksFor(INSTALLED, "general", []), []);
  assert.deepEqual(packBlocksFor(INSTALLED, "literature_history", []), []);
});

test("môn khác mượn khối thì cũng hiện", () => {
  assert.deepEqual(packBlocksFor(INSTALLED, "math", ["theorem_box", "literature.checklist"]), [
    "literature.checklist",
  ]);
});
