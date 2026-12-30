# Plan: cong-khoi-web
## Goal
Web và renderer vẽ, thêm, sửa được khối của gói môn qua `packages/design-system/src/ports/blocks.ts`. Khối không có gói thì hiện dạng chữ, không làm trắng slide và không mất dữ liệu khi lưu.
## Steps
1. Đọc spec/decisions/008-subject-pack-ports.md và packages/design-system/src/ports/blocks.ts.
2. types/elements.ts: `SlideElement` thành khối có sẵn hoặc `PackElement`. Thêm kiểu `BuiltinSlideElement` và hàm `isPackElement`. Các bảng theo 19 loại (SLIDE_ELEMENT_META, ELEMENT_FORMS...) chỉ dùng kiểu có sẵn. Không dùng `any`.
3. ElementRenderer.tsx: khối của gói thì tìm `blockModule(type)`, qua `accepts` rồi vẽ Canvas trong một error boundary. Không có module, sai dạng hoặc lỗi thì vẽ thẻ chữ gom từ dữ liệu. Error boundary phải hoạt động trong Remotion.
4. element-fit.ts và chỗ tính cỡ chữ: chiều cao lấy từ `module.height`; lỗi hoặc không có module thì ước lượng theo thẻ chữ.
5. Trang Slide: ElementPicker có thêm nhóm "Của môn học" từ installedBlockModules() (chỉ hiện khi có khối); ElementPanel dùng `module.Editor` và `problems`; không có Editor thì ghi một dòng và chỉ cho xóa. Mọi thay đổi đi qua onChange của core để giữ tự lưu và Hoàn tác. Soát slide-text.ts, element-form.ts, layout-switch.ts, SlideFields.tsx để khối của gói không làm lỗi.
6. Điểm khởi động: web (một client component ở layout gốc, chạy cả lúc SSR) và renderer (Root.tsx) gọi installBlockModules(BLOCK_MODULES) từ @lecture/subject-packs. Thêm transpilePackages và paths trong tsconfig của web và renderer.
7. Thêm test node --test cho phần không cần React: cài module, trùng tên, gom chữ, chiều cao dự phòng, sửa khối của gói không làm mất trường lạ.
## Files
- packages/design-system/src/
- packages/subject-packs/lecture_packs/index.ts
- apps/web/src/
- apps/web/next.config.ts
- apps/web/tsconfig.json
- apps/renderer/src/Root.tsx
- apps/renderer/tsconfig.json
## Locked
- packages/design-system/src/tokens/
## Check
cd apps/web && npx tsc --noEmit
