// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { splitInlineMath } from "./inline-math.ts";

const text = (value) => ({ math: false, text: value });
const math = (value) => ({ math: true, text: value });

const cases = [
  ["câu không có công thức", "Vật đứng yên", [text("Vật đứng yên")]],
  ["câu rỗng", "", []],
  ["chỉ có công thức", "$F = ma$", [math("F = ma")]],
  [
    "công thức xen giữa câu",
    "Khi $a = 0$ thì $v$ không đổi",
    [text("Khi "), math("a = 0"), text(" thì "), math("v"), text(" không đổi")],
  ],
  ["dấu đô la thật", String.raw`Giá \$5 mỗi kg`, [text("Giá $5 mỗi kg")]],
  [
    "dấu đô la thật đứng cạnh công thức",
    String.raw`Trả \$5 cho $n$ vé`,
    [text("Trả $5 cho "), math("n"), text(" vé")],
  ],
  ["thiếu dấu đóng thì để nguyên chữ", "Khi $a = 0 thì dừng", [text("Khi $a = 0 thì dừng")]],
  ["AI quên thoát dấu đô la", "Giá từ $5 tới $6 mỗi kg", [text("Giá từ $5 tới $6 mỗi kg")]],
  ["cặp dấu rỗng", "Viết $$ ở đây", [text("Viết $$ ở đây")]],
  ["lệnh LaTeX giữ nguyên", String.raw`Lực $\vec{F}$`, [text("Lực "), math(String.raw`\vec{F}`)]],
];

for (const [name, input, expected] of cases) {
  test(name, () => assert.deepEqual(splitInlineMath(input), expected));
}
