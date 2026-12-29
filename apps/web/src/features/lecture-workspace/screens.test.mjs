// Chạy: node --test (Node 22.18 trở lên đọc thẳng được file .ts).
import assert from "node:assert/strict";
import test from "node:test";
import {
  SCREENS,
  defaultScreen,
  resolveScreen,
  screenAccess,
  screenFromPathname,
  screenPath,
  slideScreenView,
} from "./screens.ts";

const draft = { status: "draft", deck: null };
const outlineReady = { status: "outline_ready", deck: null };
const slidesReady = {
  status: "slides_ready",
  deck: { deck_title: "Bài 1", slides: [] },
};

test("danh sách bốn màn hình đúng thứ tự và tên tiếng Việt", () => {
  assert.deepEqual(
    SCREENS.map((tab) => tab.id),
    ["materials", "slides", "narration", "video"],
  );
  assert.match(SCREENS[0].label, /Tài liệu/);
  assert.match(SCREENS[1].label, /Slide/);
  assert.match(SCREENS[2].label, /Lời đọc/);
  assert.match(SCREENS[3].label, /Video/);
});

test("tạo đúng địa chỉ cho từng màn hình và mã hóa mã bài giảng", () => {
  assert.equal(screenPath("lec-1", "materials"), "/lectures/lec-1/materials");
  assert.equal(screenPath("lec-1", "slides"), "/lectures/lec-1/slides");
  assert.equal(screenPath("lec-1", "narration"), "/lectures/lec-1/narration");
  assert.equal(screenPath("lec-1", "video"), "/lectures/lec-1/video");
  assert.equal(screenPath("a/b?c", "slides"), "/lectures/a%2Fb%3Fc/slides");
});

test("đọc đúng màn hình từ đường dẫn và bỏ qua đường dẫn lạ", () => {
  assert.equal(screenFromPathname("/lectures/lec-1/materials"), "materials");
  assert.equal(screenFromPathname("/lectures/lec-1/slides"), "slides");
  assert.equal(screenFromPathname("/lectures/lec-1/narration"), "narration");
  assert.equal(screenFromPathname("/lectures/lec-1/video"), "video");
  // Có dấu gạch chéo cuối hoặc query/hash vẫn nhận đúng.
  assert.equal(screenFromPathname("/lectures/lec-1/slides/"), "slides");
  assert.equal(screenFromPathname("/lectures/lec-1/video?tab=1#top"), "video");

  // Đường dẫn gốc, bước cũ, đường dẫn con thừa hoặc trang khác trả null.
  assert.equal(screenFromPathname("/lectures/lec-1"), null);
  assert.equal(screenFromPathname("/lectures/lec-1/"), null);
  assert.equal(screenFromPathname("/lectures/lec-1/outline"), null);
  assert.equal(screenFromPathname("/lectures/lec-1/prepare"), null);
  assert.equal(screenFromPathname("/lectures/lec-1/send"), null);
  assert.equal(screenFromPathname("/lectures/lec-1/slides/extra"), null);
  assert.equal(screenFromPathname("/lectures/new"), null);
  assert.equal(screenFromPathname("/"), null);
});

test("màn hình mặc định: bài nháp vào Tài liệu, còn lại vào Slide", () => {
  assert.equal(defaultScreen(draft), "materials");
  assert.equal(defaultScreen(outlineReady), "slides");
  assert.equal(defaultScreen(slidesReady), "slides");
});

test("link cũ ?step=outline luôn vào Slide, giá trị lạ rơi về mặc định theo trạng thái", () => {
  assert.equal(defaultScreen(draft, "outline"), "slides");
  assert.equal(defaultScreen(outlineReady, "outline"), "slides");
  assert.equal(defaultScreen(slidesReady, "outline"), "slides");
  // Next.js searchParams có thể truyền mảng khi tham số lặp lại.
  assert.equal(defaultScreen(draft, ["outline"]), "slides");

  // Giá trị cũ không hỗ trợ hoặc rỗng không làm hỏng điều hướng.
  assert.equal(defaultScreen(draft, ""), "materials");
  assert.equal(defaultScreen(draft, null), "materials");
  assert.equal(defaultScreen(draft, "unknown"), "materials");
  assert.equal(defaultScreen(draft, []), "materials");
  assert.equal(defaultScreen(outlineReady, "unknown"), "slides");
});

test("điều kiện mở và lý do khóa theo bảng bốn màn hình ở spec/11 mục 2", () => {
  // Tài liệu luôn mở được, kể cả khi chưa lưu bài nháp.
  assert.deepEqual(screenAccess(null, "materials"), { allowed: true, reason: null });
  assert.deepEqual(screenAccess(undefined, "materials"), { allowed: true, reason: null });
  assert.deepEqual(screenAccess(draft, "materials"), { allowed: true, reason: null });

  // Slide khóa khi chưa lưu bài nháp, mở được ngay khi đã có bài nháp.
  const unsavedSlides = screenAccess(null, "slides");
  assert.equal(unsavedSlides.allowed, false);
  assert.ok(unsavedSlides.reason && unsavedSlides.reason.trim().length > 0);
  assert.deepEqual(screenAccess(draft, "slides"), { allowed: true, reason: null });
  assert.deepEqual(screenAccess(outlineReady, "slides"), { allowed: true, reason: null });
  assert.deepEqual(screenAccess(slidesReady, "slides"), { allowed: true, reason: null });

  // Lời đọc và Video chỉ mở khi bài đã có slide (slides_ready).
  for (const lockedLecture of [null, draft, outlineReady]) {
    for (const screen of ["narration", "video"]) {
      const access = screenAccess(lockedLecture, screen);
      assert.equal(access.allowed, false);
      assert.ok(access.reason && access.reason.trim().length > 0);
    }
  }
  assert.deepEqual(screenAccess(slidesReady, "narration"), { allowed: true, reason: null });
  assert.deepEqual(screenAccess(slidesReady, "video"), { allowed: true, reason: null });
});

test("vào thẳng màn hình đang khóa thì chuyển về màn hình hợp lệ", () => {
  assert.equal(resolveScreen(draft, "materials"), "materials");
  assert.equal(resolveScreen(draft, "slides"), "slides");
  assert.equal(resolveScreen(draft, "video"), "materials");

  assert.equal(resolveScreen(outlineReady, "video"), "slides");
  assert.equal(resolveScreen(slidesReady, "video"), "video");
});

test("màn hình Slide: chưa có slide hiện dàn ý, có slide hiện SlideStep trừ khi bấm Xem dàn ý", () => {
  assert.equal(slideScreenView(draft, false), "outline");
  assert.equal(slideScreenView(draft, true), "outline");
  assert.equal(slideScreenView(outlineReady, false), "outline");
  assert.equal(slideScreenView(outlineReady, true), "outline");

  assert.equal(slideScreenView(slidesReady, false), "slides");
  assert.equal(slideScreenView(slidesReady, true), "outline");

  // Dữ liệu cũ hoặc thiếu deck dù trạng thái là slides_ready vẫn rơi về dàn ý thay vì vỡ giao diện.
  assert.equal(slideScreenView({ deck: null }, false), "outline");
});
