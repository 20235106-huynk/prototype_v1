# Tài Liệu Kỹ Thuật — AI Lecture Studio

Thư mục này ghi lại cách hệ thống được thiết kế và vận hành thực tế. Tài liệu được viết ngắn gọn, đi thẳng vào vấn đề để lập trình viên mới đọc xong có thể tự tin bắt tay vào sửa code hoặc dựng server.

---

## Nên đọc file nào trước?

| Tài liệu | Giải đáp câu hỏi gì? |
| :--- | :--- |
| [01-architecture-overview.md](01-architecture-overview.md) | Hệ thống gồm những service nào? Vì sao tách VPS riêng và GPU Runpod riêng? Làm sao không bị tràn RAM khi xuất video? |
| [02-database-and-billing.md](02-database-and-billing.md) | Database có những bảng nào? Cơ chế trừ tiền khi tạo bài, tính bù tiền khi nâng từ Slide lên Video và tự hoàn tiền khi lỗi chạy thế nào? |
| [03-design-system-and-ui.md](03-design-system-and-ui.md) | Chế độ Sáng/Tối của Web hoạt động ra sao? Làm thế nào màn hình xem trước khi gõ sửa slide giống hệt 100% với video MP4 xuất ra? |
| [04-document-and-lecture-pipeline.md](04-document-and-lecture-pipeline.md) | Khi người dùng tải lên một cuốn PDF 30 trang, hệ thống đọc chữ, quét ảnh OCR, chia mục lục `sec_01..sec_N` và soạn bài qua mấy bước? |
| [05-api-and-realtime-events.md](05-api-and-realtime-events.md) | Frontend gọi những API nào và lắng nghe các sự kiện SSE gì để vẽ thanh tiến độ? |
| [06-local-dev-and-deployment.md](06-local-dev-and-deployment.md) | **Cẩm nang sửa code thường gặp** (thêm môn học, thêm bảng màu, sửa DB) và các bước đưa dự án lên VPS + Cloudflare R2 + Runpod. |
| [07-glossary.md](07-glossary.md) | **Bảng thuật ngữ dự án**: giải thích nhanh các khái niệm sư phạm, giao diện, hạ tầng và tên biến/bảng tương ứng trong code. |
| [08-implementation-tasks.md](08-implementation-tasks.md) | **Danh sách công việc (Task Backlog)**: 24 đầu việc chia nhỏ (1–4 tiếng/task) kèm file cần sửa và tiêu chí hoàn thành để phân công cho lập trình viên. |
| [09-technical-challenges-and-solutions.md](09-technical-challenges-and-solutions.md) | **Giải pháp cho các thách thức kỹ thuật**: cách xử lý PDF 2 cột/công thức, khóa JSON bằng XGrammar, đồng bộ phụ đề WhisperX, giảm RAM Chromium, giảm cold start Runpod và chống treo job khi worker crash. |

### Ghi chú quyết định thiết kế (`spec/decisions/`)
Những lý do ngắn gọn đằng sau 3 lựa chọn kiến trúc quan trọng nhất của dự án:
- [001-hybrid-cloud-cost.md](decisions/001-hybrid-cloud-cost.md) — Vì sao kết hợp CPU VPS + Cloudflare R2 + Runpod Serverless
- [002-shared-slide-canvas.md](decisions/002-shared-slide-canvas.md) — Vì sao dùng chung một component React `<SlideCanvas />` cho cả Web lẫn Remotion
- [003-grounded-section-indexing.md](decisions/003-grounded-section-indexing.md) — Vì sao chia tài liệu thành mã mục `sec_XX` thay vì cắt chuỗi hoặc chỉ dùng tìm kiếm vector

---

## Quy ước chung trong code

- **Backend (`apps/api`)**: Python 3.12+, quản lý thư viện bằng `uv`. Nghiệp vụ đặt trong `app/domains/<tên-mảng>/` (mỗi mảng tự chứa `models.py`, `schemas.py`, logic xử lý và `router.py`), phần tạo media đặt trong `app/media/`.
- **Frontend & Video (`apps/web`, `apps/renderer`, `packages/design-system`)**: Node.js 22+, quản lý monorepo bằng `pnpm workspaces`, bật `strict: true` cho TypeScript.
- **Khóa chính & Thời gian**: Mọi bảng dùng khóa chính `UUID v4` và cột thời gian chuẩn `UTC` (`TIMESTAMPTZ`).
- **Đồng bộ màu sắc Slide**: Mọi thông số màu của 4 giao diện slide nằm ở [themes.json](../packages/design-system/src/tokens/themes.json). Cả gói TypeScript lẫn Python ([slide_spec.py](../apps/api/app/media/slide_spec.py)) đều đọc từ đây.
