// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import { keepImageUrls, replaceImageUrls } from "./media-urls.ts";

const slide = (id, key, url, title = id) => ({
  slide_id: id,
  title,
  image_key: key,
  image_url: url,
});
const lecture = (version, ...slides) => ({ content_version: version, deck: { slides } });
const urls = (value) => value.deck.slides.map((s) => s.image_url);

test("hình không đổi thì giữ URL cũ, nội dung lấy bản mới", () => {
  const prev = lecture(1, slide("s1", "a.png", "a?1"), slide("s2", "b.png", "b?1"));
  const next = lecture(2, slide("s1", "a.png", "a?2", "Tên mới"), slide("s2", "c.png", "c?2"));

  const kept = keepImageUrls(prev, next);

  assert.deepEqual(urls(kept), ["a?1", "c?2"]);
  assert.equal(kept.deck.slides[0].title, "Tên mới");
  assert.equal(kept.content_version, 2);
});

test("giữ URL theo hình, không theo vị trí slide", () => {
  const prev = lecture(1, slide("s1", "a.png", "a?1"), slide("s2", "b.png", "b?1"));
  const next = lecture(2, slide("s2", "b.png", "b?2"), slide("s1", "a.png", "a?2"));
  assert.deepEqual(urls(keepImageUrls(prev, next)), ["b?1", "a?1"]);
});

test("gỡ hình, bài chưa có slide và lần tải đầu", () => {
  const prev = lecture(1, slide("s1", "a.png", "a?1"));
  assert.deepEqual(urls(keepImageUrls(prev, lecture(2, slide("s1", null, null)))), [null]);
  assert.deepEqual(urls(keepImageUrls(null, prev)), ["a?1"]);
  const empty = { content_version: 1, deck: null };
  assert.equal(keepImageUrls(empty, prev).deck.slides[0].image_url, "a?1");
  assert.equal(keepImageUrls(prev, empty).deck, null);
});

test("lấy URL mới không đụng tới nội dung đang mở", () => {
  const current = lecture(3, slide("s1", "a.png", "a?1", "Đang mở"), slide("s2", "b.png", "b?1"));
  // Trong lúc đó máy khác đã đổi tên slide 1, đổi hình slide 2 và thêm slide 3.
  const fresh = lecture(
    5,
    slide("s1", "a.png", "a?9", "Máy khác"),
    slide("s2", "x.png", "x?9"),
    slide("s3", "z.png", "z?9")
  );

  const result = replaceImageUrls(current, fresh);

  assert.deepEqual(urls(result), ["a?9", "b?1"]);
  assert.equal(result.deck.slides[0].title, "Đang mở");
  assert.equal(result.content_version, 3);
});

test("chưa có bài thì không tự hiện bài", () => {
  assert.equal(replaceImageUrls(null, lecture(1, slide("s1", "a.png", "a?9"))), null);
});

test("không sửa thẳng tham số", () => {
  const prev = lecture(1, slide("s1", "a.png", "a?1"));
  const next = lecture(2, slide("s1", "a.png", "a?2"));
  keepImageUrls(prev, next);
  replaceImageUrls(prev, next);
  assert.deepEqual([urls(prev), urls(next)], [["a?1"], ["a?2"]]);
});
