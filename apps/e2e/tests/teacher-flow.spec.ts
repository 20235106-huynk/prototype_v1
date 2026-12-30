/** Từ tài liệu tới link cho học sinh, đúng thứ tự một giáo viên sẽ làm. */
import { statSync } from "node:fs";
import { devices, expect, test } from "@playwright/test";
import { addQuizToSlide2, expectNoSidewaysScroll, shot, storedFiles, waitForRun } from "./helpers";

// Tài khoản mặc định trong .env.example.
const EMAIL = process.env.E2E_EMAIL ?? "admin@example.com";
const PASSWORD = process.env.E2E_PASSWORD ?? "AdminPassword123!";

const LESSON = "Hàm số bậc hai";
const NEW_TITLE = "Quỹ đạo của quả bóng rổ";
const MINUTE = 60_000;

test("giáo viên soạn bài, trình chiếu, làm video và gửi học sinh", async ({ page, browser }) => {
  const crashes: string[] = [];
  page.on("pageerror", (error) => crashes.push(String(error)));
  // Các câu hỏi xác nhận của trình duyệt: xóa slide, tải khi còn slide chưa kiểm tra, xóa bài.
  page.on("dialog", (dialog) => void dialog.accept());

  const step = (name: string) => page.getByRole("button", { name });
  const slideList = page.getByRole("list", { name: "Danh sách slide" });
  const slideButton = (number: number) =>
    slideList.getByRole("button", { name: new RegExp(`^Slide ${number}( |$)`) });
  const settings = page.locator('[id$="-right"]');
  // Chữ được sửa ngay trên slide ở khung giữa.
  const slideText = (path: string) =>
    page.locator(`[data-slide-preview] [data-slide-text="${path}"]`);
  const titleInput = slideText("title");
  /** Nút mở một danh sách việc: Thêm, Bố cục, Khác hoặc ba chấm trên hình thu nhỏ. */
  const menu = (name: string) => page.getByRole("button", { name, exact: true });
  const slideMenu = menu("Thao tác với slide này");
  const openImage = async () => {
    await menu("Thêm").click();
    await page.getByRole("menuitem", { name: "Hình ảnh", exact: true }).click();
  };
  const saved = page.getByText("Đã lưu", { exact: true });

  await test.step("đăng nhập", async () => {
    await page.goto("/");
    await page.getByLabel("Email").fill(EMAIL);
    await page.getByLabel("Mật khẩu").fill(PASSWORD);
    await shot(page, "dang-nhap");
    await page.getByRole("button", { name: "Đăng nhập" }).click();
    await expect(page.getByText("Bài giảng của tôi")).toBeVisible();
    await shot(page, "trang-chu");
  });

  await test.step("tải tài liệu và điền thông tin tiết dạy", async () => {
    await page.goto("/lectures/new");
    await page.locator("#material-file").setInputFiles("fixtures/ham-so-bac-hai.md");
    await expect(page.getByText("Đang dùng: ham-so-bac-hai.md")).toBeVisible();
    await page.locator("#grade").fill("Lớp 10");
    await page.locator("#title").fill(LESSON);
    await page.locator("#minutes").fill("15");
    await page.locator("#subject").selectOption("stem_math_physics");
    await page.locator("#objectives").fill("Vẽ được parabol\nTìm được đỉnh và trục đối xứng");
    await shot(page, "chuan-bi");
    const next = page.getByRole("button", { name: "Tạo slide" });
    await next.click();
    // Tài liệu mẫu cố ý không có bài giải mẫu: hệ thống báo trước, bấm lần nữa mới đi tiếp.
    await expect(page.getByText("Tài liệu còn thiếu: Ví dụ có lời giải")).toBeVisible();
    await shot(page, "tai-lieu-con-thieu");
    await next.click();
    await expect(page).toHaveURL(/\/lectures\/[0-9a-f-]{36}/);
  });
  const lectureId = page.url().match(/lectures\/([0-9a-f-]{36})/)![1];

  await test.step("sửa và duyệt dàn ý", async () => {
    await waitForRun(page, page.locator("#outline-title-0"), 2 * MINUTE);
    await expect(step("3. Lời đọc")).toBeDisabled();
    await expect(step("4. Video")).toBeDisabled();
    await expect(page.getByText("Cần soạn slide trước")).toBeVisible();
    // Phần đầu 9 phút thì có 3 slide; AI giả lập đặt hình khoa học ở slide thứ hai.
    await page.locator("#outline-minutes-0").fill("9");
    await shot(page, "dan-y");
    await page.getByRole("button", { name: "Lưu dàn ý" }).click();
    await page.getByRole("button", { name: /^Duyệt và soạn slide/ }).click();
    await waitForRun(page, slideButton(1), 3 * MINUTE);
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/slides$`));
    await expect(step("3. Lời đọc")).toBeEnabled();
    await expect(step("4. Video")).toBeEnabled();
    await shot(page, "slide-vua-soan");
    for (const theme of ["dark", "light"]) {
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.waitForTimeout(500); // chờ hiệu ứng chuyển màu xong
      await shot(page, `slide-${theme}`);
    }
  });

  await test.step("điều hướng giữa các màn hình và dàn ý", async () => {
    await menu("Khác").click();
    await page.getByRole("menuitem", { name: "Xem dàn ý" }).click();
    await expect(page.locator("#outline-title-0")).toBeVisible();
    await page.getByRole("button", { name: "Quay lại slide" }).click();
    await expect(slideButton(1)).toBeVisible();

    await page.goto(`/lectures/${lectureId}`);
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/slides$`));
    await expect(slideButton(1)).toBeVisible();
    await page.reload();
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/slides$`));
    await expect(slideButton(1)).toBeVisible();

    const draftTitle = `${NEW_TITLE} (lưu nhanh)`;
    await slideButton(1).click();
    await titleInput.fill(draftTitle);
    await step("1. Tài liệu").click();
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/materials$`));
    await expect(page.getByRole("button", { name: "Tạo lại slide" })).toBeVisible();

    await page.goBack();
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/slides$`));
    await expect(slideButton(1)).toBeVisible();
    await expect(page.getByText(draftTitle).filter({ visible: true }).first()).toBeVisible();
  });

  await test.step("sửa chữ, thêm và xóa slide", async () => {
    // Khung giữa ở cửa sổ 1440px phải rộng hơn 600px và mỗi mục trong danh sách đều có hình thu nhỏ.
    const previewBox = await page.locator("[data-slide-preview]").boundingBox();
    expect(previewBox?.width ?? 0).toBeGreaterThan(600);

    // Trang vừa khít cửa sổ, chỉ các cột tự cuộn.
    const desktopSize = page.viewportSize() ?? { width: 1440, height: 900 };
    for (const size of [{ width: 1366, height: 768 }, desktopSize]) {
      await page.setViewportSize(size);
      await expect(page.getByLabel("Ghi chú đứng lớp")).toBeInViewport();
      const extra = await page.evaluate(
        () => document.documentElement.scrollHeight - window.innerHeight
      );
      expect(extra).toBeLessThanOrEqual(0);
    }

    const slideItems = slideList.getByRole("listitem");
    const initialCount = await slideItems.count();
    expect(initialCount).toBeGreaterThan(1);
    const thumbnails = slideList.locator("[data-slide-thumbnail]");
    await expect(thumbnails).toHaveCount(initialCount);
    const firstThumb = slideItems.first().locator("[data-slide-thumbnail]");
    await expect(firstThumb).toHaveAttribute("aria-hidden", "true");
    const firstThumbBox = await firstThumb.boundingBox();
    expect(firstThumbBox?.width ?? 0).toBeGreaterThan(0);
    expect(firstThumbBox?.height ?? 0).toBeGreaterThan(0);

    // Bấm vào hình thu nhỏ của slide 2 cũng chọn được slide 2.
    const secondThumbBox = await slideItems.nth(1).locator("[data-slide-thumbnail]").boundingBox();
    expect(secondThumbBox).not.toBeNull();
    await page.mouse.click(
      secondThumbBox!.x + secondThumbBox!.width / 2,
      secondThumbBox!.y + secondThumbBox!.height / 2,
    );
    await expect(slideButton(2)).toHaveAttribute("aria-current", "true");

    await slideButton(1).click();
    await titleInput.fill(NEW_TITLE);
    await expect(firstThumb).toContainText(NEW_TITLE);
    await expect(saved).toBeHidden();
    await expect(saved).toBeVisible();

    // Enter thêm ý mới, Backspace ở dòng trống thì bỏ dòng đó.
    await slideButton(2).click();
    await menu("Thêm").click();
    await page.getByRole("menuitem", { name: "Ý mới", exact: true }).click();
    const lines = page.locator('[data-slide-preview] [data-slide-text^="bullets."]');
    const lineCount = await lines.count();
    await expect(lines.last()).toBeFocused();
    await page.keyboard.type("Ý gõ trên slide");
    await page.keyboard.press("Enter");
    await expect(lines).toHaveCount(lineCount + 1);
    await page.keyboard.press("Backspace");
    await expect(lines).toHaveCount(lineCount);
    await expect(lines.last()).toHaveText("Ý gõ trên slide");
    await page.getByRole("toolbar").getByRole("button", { name: "Xóa" }).click();
    await expect(lines).toHaveCount(lineCount - 1);
    await expect(saved).toBeVisible();
    await slideButton(1).click();

    const slides = slideList.getByRole("button", { name: /^Slide \d+/ });
    const count = await slides.count();
    await page.getByRole("button", { name: "Thêm slide", exact: true }).click();
    await expect(slides).toHaveCount(count + 1);
    await expect(thumbnails).toHaveCount(count + 1);
    await expect(saved).toBeVisible();
    await slideMenu.click();
    await page.getByRole("menuitem", { name: "Xóa slide" }).click();
    await expect(slides).toHaveCount(count);
    // Hoàn tác lấy lại slide vừa xóa, làm lại bằng bàn phím thì xóa tiếp.
    await page.getByRole("button", { name: "Hoàn tác" }).click();
    await expect(slides).toHaveCount(count + 1);
    await page.keyboard.press("Control+Shift+Z");
    await expect(slides).toHaveCount(count);
    await expect(thumbnails).toHaveCount(count);
    await expect(saved).toBeVisible();

    await page.reload();
    await slideButton(1).click();
    await expect(page.getByText(NEW_TITLE).filter({ visible: true }).first()).toBeVisible();
    await shot(page, "sua-chu");
  });

  await test.step("đổi thứ tự slide bằng bàn phím", async () => {
    await slideButton(1).click();
    await expect(slideButton(1)).toContainText(NEW_TITLE);
    await expect(slideButton(1)).toBeFocused();

    await page.keyboard.press("Alt+ArrowDown");
    await expect(slideButton(2)).toContainText(NEW_TITLE);
    await expect(slideButton(2)).toBeFocused();

    await page.keyboard.press("Alt+ArrowUp");
    await expect(slideButton(1)).toContainText(NEW_TITLE);
    await expect(slideButton(1)).toBeFocused();
    await expect(saved).toBeVisible();
  });

  await test.step("đổi bố cục không làm mất chữ", async () => {
    const choose = async (name: string) => {
      await menu("Bố cục").click();
      await page.getByRole("menuitemradio", { name, exact: true }).click();
    };
    const lines = page.locator('[data-slide-preview] [data-slide-text^="bullets."]');
    const columns = page.locator('[data-slide-preview] [data-slide-text*="_column."]');
    await slideButton(2).click();
    await menu("Bố cục").click();
    const before = (await page.getByRole("menuitemradio", { checked: true }).textContent())!.trim();
    await page.keyboard.press("Escape");
    const texts = await lines.allTextContents();
    expect(texts.length).toBeGreaterThan(1);

    await choose("Hai cột");
    await expect(columns).toHaveText(texts);
    await choose(before);
    await expect(lines).toHaveText(texts);

    // Bố cục không đủ chỗ thì báo phần bị ẩn và cho quay lại.
    await choose("Mở đầu");
    await expect(page.getByText(/^Bố cục này chưa hiện:/).first()).toBeVisible();
    await page.getByRole("button", { name: "Quay lại bố cục cũ" }).click();
    await expect(lines).toHaveText(texts);
    await expect(saved).toBeVisible();
    await slideButton(1).click();
  });

  await test.step("sửa slide trên màn hình hẹp", async () => {
    const desktop = page.viewportSize() ?? { width: 1440, height: 900 };
    try {
      await page.setViewportSize({ width: 390, height: 844 });
      const openDrawer = page.getByRole("button", { name: "Chỉnh sửa slide" });
      const drawer = page.getByRole("dialog", { name: "Chỉnh sửa slide" });
      await expect(openDrawer).toBeVisible();
      await expectNoSidewaysScroll(page);

      // Chạm vào chữ thì mở khay gõ chữ 16px ở đáy, slide đổi theo từng phím.
      await slideText("title").click();
      const tray = page.getByRole("dialog", { name: "Sửa tiêu đề" });
      const input = tray.getByRole("textbox");
      await expect(input).toBeFocused();
      await expect(input).toHaveValue(NEW_TITLE);
      await expect(input).toHaveCSS("font-size", "16px");
      await input.fill(`${NEW_TITLE} trên điện thoại`);
      await expect(slideText("title")).toContainText("trên điện thoại");
      await input.fill(NEW_TITLE);
      await tray.getByRole("button", { name: "Xong" }).click();
      await expect(tray).toBeHidden();
      await expect(slideText("title")).toContainText(NEW_TITLE);
      await expect(saved).toBeVisible();

      await openDrawer.click();
      await expect(drawer).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(drawer).toBeHidden();
      await expect(openDrawer).toBeFocused();
    } finally {
      await page.setViewportSize(desktop);
    }
    await expect(page.getByRole("button", { name: "Chỉnh sửa slide" })).toBeHidden();
  });

  await test.step("thêm và sửa khối chuyên môn", async () => {
    await slideButton(4).click();
    await menu("Thêm").click();
    await page.getByRole("menuitem", { name: "Khối chuyên môn" }).click();
    const picker = page.getByRole("dialog", { name: "Thêm khối chuyên môn" });
    await picker.getByRole("button", { name: /^Tóm tắt ghi nhớ/ }).first().click();
    await expect(picker).toBeHidden();
    // Khối vừa thêm được chọn sẵn, cột phải hiện phần chỉnh của nó.
    const first = settings.getByLabel("Ý 1", { exact: true });
    const text = "Đỉnh parabol nằm trên trục đối xứng";
    await first.fill(text);
    const drawn = page.locator('[data-element="key_takeaways"]').filter({ visible: true });
    await expect(drawn.first()).toContainText(text);
    await expect(saved).toBeHidden();
    await expect(saved).toBeVisible();

    await first.fill("");
    await expect(page.getByText(/Slide 4.*Ý 1.*trống/).first()).toBeVisible();
    await shot(page, "khoi-con-o-trong");
    await first.fill(text);
    await expect(saved).toBeVisible();

    await page.reload();
    await slideButton(4).click();
    // Slide có thể đã có khối khác, nên tìm chữ trong đúng khối vừa thêm.
    const drawnText = page.locator(
      '[data-slide-preview] [data-element="key_takeaways"] [data-slide-text$=".items.0"]',
    );
    // Bấm vào chữ trong khối vừa gõ được ngay vừa chọn khối đó.
    await drawnText.click();
    await expect(first).toHaveValue(text);
    await drawnText.fill(`${text}.`);
    await expect(first).toHaveValue(`${text}.`);
    await shot(page, "sua-khoi-chuyen-mon");
    // Xóa khối không hỏi, nhưng lấy lại được ngay trên thông báo.
    const removeBlock = settings.getByRole("button", { name: "Xóa khối" });
    await removeBlock.click();
    await expect(drawn).toHaveCount(0);
    const removed = page.getByRole("status").filter({ hasText: "Đã xóa khối" });
    await removed.getByRole("button", { name: "Hoàn tác" }).click();
    await expect(drawn.first()).toContainText(text);
    await expect(removed).toBeHidden();
    await expect(saved).toBeVisible();
    await drawnText.click();
    await removeBlock.click();
    await expect(drawn).toHaveCount(0);
    await expect(saved).toBeHidden();
    await expect(saved).toBeVisible();
  });

  await test.step("vẽ lại hình khoa học", async () => {
    await slideButton(2).click();
    await openImage();
    await page.getByRole("button", { name: "Sửa hình" }).click();
    await page.getByLabel("Hàm số", { exact: true }).fill("x^2 - 2*x - 3");
    await expect(page.getByText("Đã vẽ lại", { exact: true })).toBeVisible({ timeout: MINUTE });
    // Khung sửa đang mở nên không được còn nút "Sửa hình" nào sót lại.
    await expect(page.getByRole("button", { name: "Sửa hình" })).toHaveCount(0);
    await shot(page, "hinh-ve-lai");
  });

  await test.step("thêm hình của giáo viên và hình AI", async () => {
    const remove = page.getByRole("button", { name: "Gỡ hình" });
    const createByAi = page.getByRole("button", { name: /^Tạo bằng AI/ });
    // Slide 1 "Mở đầu" và slide 3 "Hai cột" không có chỗ đặt hình.
    for (const number of [1, 3]) {
      await slideButton(number).click();
      await openImage();
      await expect(page.getByText(/^Bố cục này không có chỗ đặt hình/)).toBeVisible();
      await expect(createByAi).toBeDisabled();
      await expect(page.locator("#slide-image")).toBeDisabled();
    }
    await shot(page, "bo-cuc-khong-co-hinh");

    await slideButton(4).click();
    await openImage();
    await expect(remove).toBeHidden();
    await page.locator("#slide-image").setInputFiles("fixtures/hinh-tron.png");
    await expect(remove).toBeVisible();
    await shot(page, "hinh-cua-giao-vien");

    await slideButton(5).click();
    await openImage();
    await expect(remove).toBeHidden();
    await createByAi.click();
    await waitForRun(page, remove, 2 * MINUTE);
    await shot(page, "hinh-ai");
  });

  await test.step("chọn hình có sẵn trong kho", async () => {
    // Hình AI vừa vẽ ở slide 5 đã vào kho, slide 4 dùng lại miễn phí.
    await slideButton(4).click();
    await openImage();
    const openLibrary = page.getByRole("button", { name: "Chọn từ thư viện (miễn phí)" });
    const library = page.getByRole("dialog", { name: "Thư viện hình của môn" });
    await openLibrary.click();
    const image = library.getByRole("button", { name: /^Dùng hình / }).first();
    await expect(image).toBeVisible();
    for (const theme of ["dark", "light"]) {
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.waitForTimeout(500); // chờ hiệu ứng chuyển màu xong
      await shot(page, `kho-hinh-${theme}`);
    }

    await library.getByLabel("Tìm hình").fill("không có hình nào tên thế này");
    await expect(library.getByText("Chưa có hình phù hợp")).toBeVisible();
    await library.getByLabel("Tìm hình").fill("");
    const attached = page.waitForResponse(
      (r) => r.request().method() === "PUT" && r.url().endsWith("/image")
    );
    await image.click();
    expect((await attached).status()).toBe(200);
    await expect(library).toBeHidden();
    await expect(page.getByRole("button", { name: "Gỡ hình" })).toBeVisible();
    await expect(page.getByText("Hình AI", { exact: true }).first()).toBeVisible();
    await shot(page, "hinh-tu-kho");

    // Bàn phím: Esc đóng hộp thoại và trả con trỏ về nút đã mở.
    await openLibrary.click();
    await expect(library).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(library).toBeHidden();
    await expect(openLibrary).toBeFocused();
  });

  await test.step("tải PowerPoint", async () => {
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "Tải PowerPoint" }).click();
    const download = await downloading;
    expect(download.suggestedFilename()).toBe(`${LESSON}.pptx`);
    await download.saveAs("results/bai-giang.pptx");
    expect(statSync("results/bai-giang.pptx").size).toBeGreaterThan(20_000);
  });

  await test.step("đứng lớp với hai màn hình", async () => {
    const removeQuiz = await addQuizToSlide2(page, lectureId);
    await page.getByRole("link", { name: "Đứng lớp" }).click();
    const opening = page.waitForEvent("popup");
    await page.getByRole("button", { name: "Hai màn hình" }).click();
    const audience = await opening;
    audience.on("pageerror", (error) => crashes.push(`màn học sinh: ${error}`));
    const shownTitle = audience.getByText(NEW_TITLE).filter({ visible: true }).first();
    await expect(shownTitle).toBeVisible();
    await shot(page, "man-giao-vien");
    await shot(audience, "man-hoc-sinh");

    await page.bringToFront();
    await page.keyboard.press("ArrowRight");
    await expect(page.getByText(/^Slide 2 \//).filter({ visible: true }).last()).toBeVisible();
    await expect(shownTitle).toBeHidden();
    await shot(audience, "man-hoc-sinh-slide-2");

    // Đáp án chỉ hiện khi giáo viên muốn, và tự giấu lại khi rời slide.
    const showAnswer = page.getByRole("button", { name: "Hiện đáp án" });
    const answer = audience.locator("[data-correct]");
    await expect(audience.locator("[data-option]").filter({ visible: true })).toHaveCount(3);
    await expect(answer).toHaveCount(0);
    await showAnswer.click();
    await expect(answer).toHaveCount(1);
    await expect(audience.getByText("Đáp án B")).toBeVisible();
    await shot(page, "man-giao-vien-hien-dap-an");
    await shot(audience, "man-hoc-sinh-hien-dap-an");
    await page.getByRole("button", { name: "Ẩn đáp án" }).click();
    await expect(answer).toHaveCount(0);
    await page.keyboard.press("a");
    await expect(answer).toHaveCount(1);
    await page.keyboard.press("ArrowRight");
    await expect(page.getByText(/^Slide 3 \//).filter({ visible: true }).last()).toBeVisible();
    await expect(showAnswer).toBeHidden();
    await page.keyboard.press("ArrowLeft");
    await expect(showAnswer).toBeVisible();
    await expect(answer).toHaveCount(0);

    await audience.close();
    await expect(page.getByRole("button", { name: "Mở lại cửa sổ học sinh" })).toBeVisible();

    await page.getByRole("button", { name: "Đổi cách chiếu" }).click();
    await page.getByRole("button", { name: "Một màn hình" }).click();
    await expect(page.locator("[data-option]").filter({ visible: true })).toHaveCount(3);
    await expect(page.locator("[data-correct]")).toHaveCount(0);
    await shot(page, "mot-man-hinh-cau-hoi");
    await showAnswer.click();
    await expect(page.locator("[data-correct]")).toHaveCount(1);
    await shot(page, "mot-man-hinh-dap-an");
    await page.evaluate(() => (document.fullscreenElement ? document.exitFullscreen() : undefined));
    await removeQuiz();
    await page.getByRole("link", { name: "Quay lại bài" }).click();
  });

  await test.step("viết lời đọc, xem trước, chỉnh cảnh và nghe thử", async () => {
    await step("3. Lời đọc").click();
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/narration$`));
    await page.getByRole("button", { name: /^Viết lời đọc cho \d+ slide/ }).click();
    // Có lời đọc rồi thì câu 1 mới có nút tạo giọng.
    const written = page.getByRole("button", { name: /^(Tạo giọng|Nghe) câu 1/ });
    await waitForRun(page, written, 3 * MINUTE);

    const sceneList = page.getByRole("list", { name: "Danh sách cảnh" });
    const sceneButton = (number: number) =>
      sceneList.getByRole("button", { name: new RegExp(`^Cảnh ${number}( |$)`) });
    await expect(sceneButton(1)).toBeVisible();
    await expect(sceneButton(2)).toBeVisible();

    // Trang Lời đọc chỉ hiện slide đứng yên, không có trình phát và thanh tua.
    await expect(page.locator("[data-scene-preview]")).toBeVisible();
    await expect(page.getByLabel("Thanh tua video")).toHaveCount(0);

    // Nghe cả cảnh 1: nút đổi thành Dừng khi âm thanh đang phát.
    await sceneButton(1).click();
    await page.getByRole("button", { name: /^Nghe cả cảnh/ }).click();
    await expect(page.getByRole("button", { name: "Dừng", exact: true })).toBeVisible();
    await shot(page, "loi-doc");

    // Nghe riêng câu 1, rồi cho đọc lại dù chữ không đổi.
    await page.getByRole("button", { name: /^(Nghe|Dừng) câu 1$/ }).click();
    const reread = page.waitForResponse(
      (r) =>
        r.url().endsWith("/narration/preview") &&
        Boolean((r.request().postDataJSON() as { reread?: boolean } | null)?.reread)
    );
    await page.getByRole("button", { name: /^Đọc lại câu 1/ }).click();
    expect((await reread).status()).toBe(200);

    // Chọn một từ có thật trong lời đọc cảnh 1, mở Cách đọc, nghe thử và lưu.
    const narrationBox = page.locator('textarea[id^="scene-narration-"]').first();
    const originalNarration = await narrationBox.inputValue();
    const wordMatch = originalNarration.match(/\p{L}{2,}/u);
    expect(wordMatch).not.toBeNull();
    const pickedTerm = wordMatch![0];
    const pickedStart = wordMatch!.index!;
    const pickedEnd = pickedStart + pickedTerm.length;
    await narrationBox.evaluate(
      (el: HTMLTextAreaElement, range: { start: number; end: number }) => {
        el.focus();
        el.setSelectionRange(range.start, range.end);
      },
      { start: pickedStart, end: pickedEnd }
    );

    await page.getByRole("button", { name: "Cách đọc", exact: true }).click();
    const termInput = page.locator("#pronunciation-inline-term");
    const readingInput = page.locator("#pronunciation-inline-reading");
    await expect(termInput).toHaveValue(pickedTerm);

    const trialReading = "phát âm thử độc nhất";
    const updatedReading = "phát âm sửa độc nhất";
    await readingInput.fill(trialReading);

    const trialPreviewRes = page.waitForResponse((r) => {
      if (r.request().method() !== "POST" || !r.url().endsWith("/narration/preview")) return false;
      const body = r.request().postDataJSON() as {
        trial?: { term?: string; reading?: string };
      } | null;
      return body?.trial?.term === pickedTerm && body?.trial?.reading === trialReading;
    });
    await page.getByRole("button", { name: /^Nghe thử/ }).click();
    expect((await trialPreviewRes).status()).toBe(200);
    await expect(page.getByRole("button", { name: "Dừng", exact: true })).toBeVisible();

    const savePronunciationRes = page.waitForResponse(
      (r) =>
        (r.request().method() === "POST" || r.request().method() === "PATCH") &&
        r.url().includes("/pronunciations")
    );
    await page.getByRole("button", { name: "Lưu", exact: true }).click();
    expect([200, 201]).toContain((await savePronunciationRes).status());
    await expect(page.getByText("Đã lưu. Dùng cho mọi bài của bạn.")).toBeVisible();

    // Lời đọc và khung xem trước (kèm phụ đề) luôn giữ chữ chuẩn, không chứa cách đọc.
    await expect(narrationBox).toHaveValue(originalNarration);
    await expect(page.locator("[data-scene-preview]")).not.toContainText(trialReading);
    await page.getByRole("button", { name: "Đóng", exact: true }).click();

    // Vào trang Cách đọc của tôi, thấy mục vừa lưu, sửa rồi tải lại vẫn còn.
    await page.getByRole("button", { name: "Tài khoản" }).click();
    await page.getByRole("link", { name: "Cách đọc của tôi" }).first().click();
    await expect(page).toHaveURL(/\/pronunciations$/);
    await expect(page.getByRole("heading", { name: "Cách đọc của tôi" })).toBeVisible();

    const entryRow = page
      .locator("tr, [data-pronunciation-row]")
      .filter({ hasText: pickedTerm })
      .first();
    await expect(entryRow).toContainText(trialReading);
    await entryRow.getByRole("button", { name: "Sửa", exact: true }).click();
    // Đang sửa thì từ nằm trong ô nhập, không còn là chữ trên dòng, nên tìm thẳng ô.
    await page.getByLabel("Sửa cách đọc").fill(updatedReading);
    const patchPronunciationRes = page.waitForResponse(
      (r) => r.request().method() === "PATCH" && r.url().includes("/pronunciations/")
    );
    await page.getByRole("button", { name: "Lưu", exact: true }).click();
    expect((await patchPronunciationRes).status()).toBe(200);
    await expect(entryRow).toContainText(updatedReading);

    await page.reload();
    await expect(page).toHaveURL(/\/pronunciations$/);
    const reloadedRow = page
      .locator("tr, [data-pronunciation-row]")
      .filter({ hasText: pickedTerm })
      .first();
    await expect(reloadedRow).toContainText(updatedReading);

    // Chụp ảnh trang Cách đọc của tôi ở nền tối và nền sáng, kiểm tra 390px không kéo ngang.
    for (const theme of ["dark", "light"]) {
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.waitForTimeout(500); // chờ hiệu ứng chuyển màu xong
      await shot(page, `cach-doc-${theme}`);
    }
    const desktopViewport = page.viewportSize() ?? { width: 1440, height: 900 };
    try {
      await page.setViewportSize({ width: 390, height: 844 });
      await expectNoSidewaysScroll(page);
    } finally {
      await page.setViewportSize(desktopViewport);
    }

    // Quay lại màn hình Lời đọc và chạy tiếp các bước phía sau như cũ.
    await page.goto(`/lectures/${lectureId}/narration`);
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/narration$`));
    await expect(sceneButton(1)).toBeVisible();

    // Đổi khoảng nghỉ ở cảnh 2 rồi tải lại trang vẫn còn.
    await sceneButton(2).click();
    const pauseInput = page.getByLabel("Nghỉ sau khi đọc (giây)");
    const savedPause = page.waitForResponse(
      (r) => r.request().method() === "PATCH" && r.url().endsWith("/deck")
    );
    await pauseInput.fill("1.5");
    await pauseInput.press("Enter");
    expect((await savedPause).status()).toBe(200);

    await page.reload();
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/narration$`));
    await sceneButton(2).click();
    await expect(page.getByLabel("Nghỉ sau khi đọc (giây)")).toHaveValue("1.5");

    // Ẩn một cảnh rồi hiện lại.
    const visibleToggle = page.getByLabel("Hiện trong video");
    const savedHide = page.waitForResponse(
      (r) => r.request().method() === "PATCH" && r.url().endsWith("/deck")
    );
    await visibleToggle.uncheck();
    expect((await savedHide).status()).toBe(200);
    await expect(sceneButton(2)).toContainText("Đang ẩn");

    const savedShow = page.waitForResponse(
      (r) => r.request().method() === "PATCH" && r.url().endsWith("/deck")
    );
    await visibleToggle.check();
    expect((await savedShow).status()).toBe(200);
    await expect(sceneButton(2)).not.toContainText("Đang ẩn");

    // Chụp ảnh màn hình Lời đọc ở nền tối và nền sáng.
    for (const theme of ["dark", "light"]) {
      await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
      await page.waitForTimeout(500); // chờ hiệu ứng chuyển màu xong
      await shot(page, `loi-doc-${theme}`);
    }

    // Màn hình hẹp 390px không kéo ngang và mở được ngăn kéo chỉnh cảnh.
    const desktop = page.viewportSize() ?? { width: 1440, height: 900 };
    try {
      await page.setViewportSize({ width: 390, height: 844 });
      const openDrawer = page.getByRole("button", { name: "Chỉnh cảnh & giọng" });
      const drawer = page.getByRole("dialog", { name: "Chỉnh cảnh & giọng" });
      await expect(openDrawer).toBeVisible();
      await expectNoSidewaysScroll(page);
      await openDrawer.click();
      await expect(drawer).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(drawer).toBeHidden();
    } finally {
      await page.setViewportSize(desktop);
    }

    // Sửa slide này mở đúng slide 2 ở màn hình Slide rồi quay lại Lời đọc.
    await sceneButton(2).click();
    await page.getByRole("button", { name: "Sửa slide này" }).click();
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/slides$`));
    await expect(slideButton(2)).toHaveAttribute("aria-current", "true");
    await step("3. Lời đọc").click();
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/narration$`));
  });

  await test.step("làm video", async () => {
    await page.getByRole("button", { name: "Tiếp tục đến Video" }).click();
    await expect(page).toHaveURL(new RegExp(`/lectures/${lectureId}/video$`));
    await expect(page.locator("[data-scene-preview]")).toBeVisible();
    await page.getByRole("button", { name: /^Làm video/ }).click();
    await shot(page, "hoi-phi-video");
    await page.getByRole("button", { name: /^Đồng ý, trừ/ }).click();
    await waitForRun(page, page.getByLabel("Video bài giảng"), 20 * MINUTE);
    await shot(page, "video-xong");
  });

  await test.step("học sinh xem trên điện thoại", async () => {
    await page.getByRole("button", { name: "Bật link chia sẻ" }).click();
    const link = await page.locator("#share-link").inputValue();

    // Giữ Chrome thật (có H.264), chỉ mượn cỡ màn hình và cảm ứng của điện thoại.
    const phone = await browser.newContext({ ...devices["Pixel 7"], locale: "vi-VN" });
    const student = await phone.newPage();
    student.on("pageerror", (error) => crashes.push(`trang học sinh: ${error}`));
    await student.goto(link);
    await expect(student.getByRole("heading", { name: LESSON })).toBeVisible();
    await expectNoSidewaysScroll(student);

    const video = student.getByLabel("Video bài giảng");
    const readTime = () => video.evaluate((el: HTMLVideoElement) => el.currentTime);
    await student.getByLabel("Tốc độ phát").selectOption("1.5");
    const chapters = student.getByRole("navigation", { name: "Các phần trong video" });
    await chapters.getByRole("button").last().click();
    await expect.poll(readTime).toBeGreaterThan(5);
    const jumped = await readTime();
    await expect.poll(readTime).toBeGreaterThan(jumped + 1);
    expect(await video.evaluate((el: HTMLVideoElement) => el.playbackRate)).toBe(1.5);
    await shot(student, "trang-hoc-sinh");

    await page.getByRole("button", { name: "Tắt link chia sẻ" }).click();
    await expect(page.locator("#share-link")).toBeHidden();
    await student.reload();
    await expect(student.getByText("Link không còn hoạt động")).toBeVisible();
    await shot(student, "link-da-tat");
    await phone.close();
  });

  await test.step("xóa bài thì file trong MinIO cũng mất", async () => {
    const before = storedFiles(lectureId);
    expect(before.some((line) => line.endsWith(".mp4"))).toBe(true);
    await page.goto("/");
    await expect(page.getByText(LESSON)).toBeVisible();
    await page.getByRole("button", { name: "Xóa" }).first().click();
    await expect(page.getByText("Chưa có bài nào.")).toBeVisible();
    await expect.poll(() => storedFiles(lectureId), { timeout: MINUTE }).toEqual([]);
  });

  expect(crashes).toEqual([]);
});
