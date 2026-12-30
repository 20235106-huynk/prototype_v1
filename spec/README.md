# Tài Liệu Kỹ Thuật — AI Lecture Studio

Thư mục này ghi lại cách hệ thống được thiết kế, tổ chức dữ liệu và vận hành thực tế. Bộ tài liệu được chia thành **4 nhóm theo luồng đọc tự nhiên** để lập trình viên mới đọc xong có thể nắm vững kiến trúc và bắt tay ngay vào task.

---

## 1. Bản đồ tài liệu (`01` → `11`)

> **Đọc đầu tiên: [11-user-flow.md](11-user-flow.md)** — luồng sử dụng của giáo viên, là căn cứ cho các tài liệu còn lại. Tài liệu mô tả cả phần **mục tiêu chưa có trong code**; những chỗ đó được ghi kèm mã thẻ `PR-*`.

### Phần I — Kiến trúc & Dữ liệu nền tảng
| Tài liệu | Nội dung trọng tâm |
| :--- | :--- |
| [01-architecture-overview.md](01-architecture-overview.md) | Toàn cảnh các service, lý do tách CPU VPS + Cloudflare R2 + Vast.ai Serverless GPU và cách kiểm soát RAM khi xuất video. |
| [02-database-and-billing.md](02-database-and-billing.md) | Sơ đồ bảng PostgreSQL (`pgvector`), xác thực JWT/SSE và cơ chế khóa dòng chống trừ trùng / tự động hoàn credit. |

### Phần II — Giao diện, Design System & Luồng AI
| Tài liệu | Nội dung trọng tâm |
| :--- | :--- |
| [03-design-system-and-ui.md](03-design-system-and-ui.md) | Biến màu Sáng/Tối của Web, 4 bảng màu & 8 bố cục nền, và cách dùng chung `<SlideCanvas />` `1920×1080` giữa Web với Remotion. |
| [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md) | **Design System 3 tầng theo môn học**, bộ `SlideElement` chuyên ngành và **Kho Visual Element AI tách nền PNG (`pgvector`) tái sử dụng**. |
| [05-document-and-lecture-pipeline.md](05-document-and-lecture-pipeline.md) | Luồng đọc file & Hybrid OCR, đánh mã mục lục `sec_01..sec_N`, Gói môn học, tiêu chuẩn môn và chương trình dạy do người dùng nạp, quy trình 4 bước soạn, kiểm tra chéo chống bịa nguồn và tinh chỉnh cả bài. |
| [06-api-and-realtime-events.md](06-api-and-realtime-events.md) | Hợp đồng REST API (`/api/v1/*`), cấu trúc JSON tạo bài giảng, danh sách sự kiện SSE và mã lỗi HTTP. |

### Phần III — Giải pháp kỹ thuật sâu & Vận hành
| Tài liệu | Nội dung trọng tâm |
| :--- | :--- |
| [07-technical-challenges-and-solutions.md](07-technical-challenges-and-solutions.md) | Giải pháp thực chiến cho **7 bài toán khó**: PDF 2 cột/công thức, khóa cấu trúc JSON, phụ đề khớp giọng đọc, giảm RAM Chromium, giảm Cold Start GPU, chống treo job `SIGKILL` và tách nền/tái sử dụng ảnh AI. |
| [08-local-dev-and-deployment.md](08-local-dev-and-deployment.md) | Cẩm nang *"Muốn sửa X thì mở file nào?"* và hướng dẫn triển khai lên VPS + Cloudflare R2 + Vast.ai. |

### Phần IV — Tra cứu & Kế hoạch phát triển
| Tài liệu | Nội dung trọng tâm |
| :--- | :--- |
| [09-glossary.md](09-glossary.md) | Bảng thuật ngữ đối chiếu khái niệm nghiệp vụ/sư phạm với tên class, hàm và bảng trong code. |
| [10-implementation-tasks.md](10-implementation-tasks.md) | **Backlog 83 thẻ Trello** (1 thẻ = 1 Pull Request nhỏ, 1–2.5 giờ, 80–300 dòng) chia theo 8 track, kèm cấu hình cột/nhãn Trello, checklist copy-paste và kế hoạch 6 Sprint. |

---

## 2. Ghi chú quyết định thiết kế (`spec/decisions/` — ADR)

Lý do ngắn gọn đằng sau các lựa chọn kiến trúc cốt lõi của dự án:
- [001-hybrid-cloud-cost.md](decisions/001-hybrid-cloud-cost.md) — Vì sao kết hợp CPU VPS + Cloudflare R2 + GPU serverless
- [002-shared-slide-canvas.md](decisions/002-shared-slide-canvas.md) — Vì sao dùng chung một component React `<SlideCanvas />` cho cả Web lẫn Remotion
- [003-grounded-section-indexing.md](decisions/003-grounded-section-indexing.md) — Vì sao chia tài liệu thành mã mục `sec_XX` thay vì cắt chuỗi hoặc chỉ dùng tìm kiếm vector
- [004-layered-subject-design-and-reusable-elements.md](decisions/004-layered-subject-design-and-reusable-elements.md) — Vì sao dùng Design System 3 tầng theo môn học và Kho Visual Element AI tách nền tái sử dụng
- [005-stepwise-lecture-flow.md](decisions/005-stepwise-lecture-flow.md) — Vì sao soạn bài theo từng bước, slide là chính và video là nhánh tùy chọn
- [006-tikz-science-figures.md](decisions/006-tikz-science-figures.md) — Vì sao hình khoa học do TikZ vẽ từ thông số, AI không tính toán
- [007-ai-model-choices.md](decisions/007-ai-model-choices.md) — Vì sao chọn VieNeu-TTS v3 Turbo cho giọng đọc (phần LLM và tạo hình đã thay bằng 009)
- [008-subject-pack-ports.md](decisions/008-subject-pack-ports.md) — Vì sao core có cổng và mỗi môn là một module cắm vào
- [009-hosted-llm-and-image-api.md](decisions/009-hosted-llm-and-image-api.md) — Vì sao gọi API cho LLM và tạo hình thay vì tự chạy model
- [010-paddleocr-vl-for-ocr.md](decisions/010-paddleocr-vl-for-ocr.md) — Vì sao đọc chữ trong sách bằng PaddleOCR-VL thay cho LLM hoặc MinerU
- [011-gpu-workers-on-vast.md](decisions/011-gpu-workers-on-vast.md) — Vì sao chạy giọng đọc và OCR trên Vast.ai thay cho Runpod

---

## 3. Lộ trình đọc nhanh theo vai trò (15–20 phút)

- **Thành viên mới vào team**: Đọc `11` → `01` → `09` (Glossary) → mục Cẩm nang sửa code trong `08`.
- **Frontend & Design System / Remotion**: Đọc `11` → `03` → `04` → `06` → nhận thẻ `PR-FE-*`, `PR-DS-*` và `PR-LIB-06` trong `10`.
- **Backend & AI Pipeline**: Đọc `11` → `02` → `05` → `04` (mục 3–4) → `07` → nhận thẻ `PR-FLOW-*`, `PR-TEST-*`, `PR-CORE-*`, `PR-PIPE-*`, `PR-LIB-*` và `PR-AI-*` trong `10`.
- **Triển khai Hạ tầng / DevOps**: Đọc `01` → `08` → `07` (mục 4–6) → nhận thẻ `PR-OPS-*` và `PR-AI-01` trong `10`.

---

## 4. Quy ước khi sửa tài liệu

- Muốn đổi luồng sử dụng, mức phí hay quy tắc trạng thái thì sửa `11` trước, rồi mới sửa các tài liệu khác theo.
- Phần nào chưa có trong code thì ghi rõ là mục tiêu và kèm mã thẻ, để người đọc khỏi đi tìm.
- Đổi hành vi của tính năng nào thì nhớ sửa cả thẻ tương ứng trong `10`.

---

## 5. Quy ước chung trong code

- **Backend (`apps/api`)**: Python 3.12+, quản lý gói bằng `uv`. Nghiệp vụ đặt trong `app/domains/<tên-mảng>/` (mỗi mảng tự chứa `models.py`, `schemas.py`, logic xử lý và `router.py`), phần tạo media đặt trong `app/media/`.
- **Frontend & Video (`apps/web`, `apps/renderer`, `packages/design-system`)**: Node.js 22+, quản lý monorepo bằng `pnpm workspaces`, bật `strict: true` cho TypeScript.
- **Khóa chính & Thời gian**: Mọi bảng dùng khóa chính `UUID v4` và cột thời gian chuẩn `UTC` (`TIMESTAMPTZ`).
- **Đồng bộ màu sắc Slide**: Mọi thông số màu của 4 giao diện slide nằm ở [themes.json](../packages/design-system/src/tokens/themes.json). Cả gói TypeScript lẫn Python ([slide_spec.py](../apps/api/app/media/slide_spec.py)) đều đọc từ đây.
