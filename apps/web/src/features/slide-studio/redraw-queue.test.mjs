// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { createRedrawQueue } from "./redraw-queue.ts";

const settle = () => new Promise((resolve) => setImmediate(resolve));

/** draw giữ lại từng lượt vẽ, gọi finish() để cho lượt đang chạy kết thúc. */
function setup(t) {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const drawn = [];
  const waiting = [];
  const queue = createRedrawQueue((value) => {
    drawn.push(value);
    return new Promise((resolve) => waiting.push(resolve));
  }, 1000);
  const finish = async () => {
    waiting.shift()();
    await settle();
  };
  return { queue, drawn, finish, tick: (ms) => t.mock.timers.tick(ms) };
}

test("ngừng gõ mới vẽ, và chỉ vẽ bản cuối", (t) => {
  const { queue, drawn, tick } = setup(t);
  queue.push("a");
  tick(600);
  queue.push("b");
  tick(999);
  assert.deepEqual(drawn, []);
  assert.equal(queue.hasPending(), true);
  tick(1);
  assert.deepEqual(drawn, ["b"]);
  assert.equal(queue.hasPending(), false);
});

test("sửa tiếp trong lúc vẽ thì vẽ bản cuối sau khi lượt trước xong", async (t) => {
  const { queue, drawn, finish, tick } = setup(t);
  queue.push("a");
  tick(1000);
  queue.push("b");
  queue.push("c");
  tick(5000);
  assert.deepEqual(drawn, ["a"]);
  assert.equal(queue.hasPending(), true);
  await finish();
  tick(1000);
  assert.deepEqual(drawn, ["a", "c"]);
});

test("form đang sai thì hủy lượt chờ", (t) => {
  const { queue, drawn, tick } = setup(t);
  queue.push("a");
  queue.cancel();
  tick(5000);
  assert.deepEqual(drawn, []);
  assert.equal(queue.hasPending(), false);
});

test("đóng khung thì vẽ ngay phần đang chờ", async (t) => {
  const { queue, drawn, finish } = setup(t);
  queue.push("a");
  queue.flush();
  assert.deepEqual(drawn, ["a"]);
  queue.push("b");
  queue.flush();
  assert.deepEqual(drawn, ["a"]);
  await finish();
  assert.deepEqual(drawn, ["a", "b"]);
  await finish();
  queue.flush();
  assert.deepEqual(drawn, ["a", "b"]);
});

test("một lượt vẽ hỏng không làm kẹt lượt sau", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const drawn = [];
  const queue = createRedrawQueue(async (value) => {
    drawn.push(value);
    if (value === "a") throw new Error("hỏng");
  }, 1000);
  queue.push("a");
  t.mock.timers.tick(1000);
  await settle();
  queue.push("b");
  t.mock.timers.tick(1000);
  assert.deepEqual(drawn, ["a", "b"]);
});
