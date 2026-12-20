# 08. Danh Sách Công Việc Cho Lập Trình Viên (Task Backlog)

Danh sách dưới đây chia nhỏ toàn bộ phần việc cần làm tiếp theo để đưa `prototype_v1` từ bản chạy khung hoàn chỉnh lên sản phẩm thực tế cho người dùng.

**Nguyên tắc chia việc:**
- Mỗi task có độ lớn từ **1 đến 4 tiếng** (vừa gọn cho 1 buổi làm việc và 1 Pull Request nhỏ dễ review).
- Các task đánh mã theo nhóm để dễ phân công song song cho người làm Backend, Frontend và AI/Hạ tầng.

---

## Nhóm 1: Kiểm thử tự động & Gia cố phần lõi Backend (`apps/api`)

### `[BE-01]` Thiết lập khung chạy Pytest & Database test độc lập — *2.5 giờ*
- **File liên quan**: `apps/api/pyproject.toml`, tạo mới `apps/api/tests/conftest.py`
- **Việc cần làm**: Cấu hình `pytest-asyncio`, tạo fixture khởi chạy transaction rollback hoặc schema test tạm thời trên PostgreSQL kèm `httpx.AsyncClient` bọc quanh `app` trong `app/main.py`. Luôn ép `*_MOCK_MODE=true` trong môi trường test.
- **Xong khi**: Chạy `cd apps/api && uv run pytest` xanh với 1 bài test kiểm tra `GET /health` trả về `200`.

### `[BE-02]` Viết bộ test chống trừ trùng & tự hoàn tiền Credit — *2.5 giờ*
- **File liên quan**: `apps/api/app/domains/credits/service.py`, tạo mới `apps/api/tests/test_credits.py`
- **Việc cần làm**: Viết test kiểm tra 3 tình huống: (1) hai request gọi `charge_for_job` đồng thời bằng `asyncio.gather` khi user chỉ đủ tiền cho 1 job (1 bên thành công, 1 bên trả `402`), (2) nâng cấp từ `slides` lên `video` trừ đúng `+15 credits`, (3) job lỗi tự ghi `job_refund` trả đủ số dư.
- **Xong khi**: Toàn bộ các ca biên về số dư âm, số tiền bằng `0` và hoàn tiền đều có assert kiểm tra khớp cả `users.credit_balance` lẫn bảng `credit_transactions`.

### `[BE-03]` Viết test luồng Upload tài liệu & Chia mục lục `sec_XX` — *2 giờ*
- **File liên quan**: `apps/api/app/domains/materials/parser.py`, `indexer.py`, tạo mới `apps/api/tests/test_materials.py`
- **Việc cần làm**: Tạo các file mẫu nhỏ trong bộ nhớ (`.md`, `.docx`, `.pptx`, `.pdf` có chữ và ảnh `.png` qua mock OCR) gửi vào `POST /api/v1/materials/upload`. Kiểm tra file >25 MB bị chặn `413` và file hợp lệ sinh ra đúng các dòng `sec_01`, `sec_02` trong `material_sections`.
- **Xong khi**: Test pass cho cả 5 định dạng file phổ biến mà không cần kết nối mạng ra ngoài.

### `[BE-04]` Thêm HNSW Vector Index cho bảng `material_sections` — *1.5 giờ*
- **File liên quan**: `apps/api/app/domains/materials/models.py`, tạo migration mới trong `apps/api/alembic/versions/`
- **Việc cần làm**: Tạo bản migration Alembic `0003_add_pgvector_hnsw_index.py` (nối tiếp `0002_custom_subject_packs`) đánh chỉ mục `USING hnsw (embedding vector_cosine_ops)` trên cột `material_sections.embedding` để khi tài liệu nhiều lên, truy vấn `cosine_distance` không phải quét tuần tự cả bảng.
- **Xong khi**: Chạy `alembic upgrade head` và `alembic downgrade -1` thông suốt không báo lỗi.

### `[BE-05]` Giới hạn tần suất gọi API (Rate Limit) bằng Redis — *2 giờ*
- **File liên quan**: `apps/api/app/core/redis.py`, `apps/api/app/domains/auth/router.py`, `lectures/router.py`
- **Việc cần làm**: Viết một dependency nhẹ dùng bộ đếm `INCR` + `EXPIRE` trên Redis để chặn brute-force đăng nhập (tối đa 10 lần/phút mỗi IP tại `/auth/login`), giới hạn gọi trợ lý tạo môn học (`POST /packs/generate-draft`, tối đa 10 lần/phút) và chống bấm tạo job liên tục (tối đa 5 job/phút mỗi user tại `POST /lectures`).
- **Xong khi**: Gửi vượt ngưỡng trả về mã `429 Too Many Requests` kèm thông báo tiếng Việt rõ ràng.

### `[BE-05b]` Viết test quyền riêng tư & luồng AI tạo Gói môn học tùy chỉnh — *2 giờ*
- **File liên quan**: `apps/api/app/domains/lectures/router.py`, `pack_assistant.py`, tạo mới `apps/api/tests/test_subject_packs.py`
- **Việc cần làm**: Kiểm tra trọn vòng đời gói môn học: (1) gọi `POST /api/v1/packs/generate-draft` sinh bản nháp hợp lệ, (2) User A lưu gói riêng (`POST /packs`) thì User B gọi `GET /packs` không nhìn thấy và không sửa/xóa được của User A, (3) Admin đánh dấu `is_public=true` thì mọi user đều thấy, (4) cố tình xóa gói mặc định `general` trả về `400`.
- **Xong khi**: Toàn bộ test phân quyền giữa các user và tạo bài giảng bằng `slug` gói tự tạo đều xanh.

---

## Nhóm 2: Hoàn thiện Giao diện Web & Trình sửa Slide (`apps/web` + `packages/design-system`)

### `[FE-01]` Tự động làm mới JWT khi hết hạn 60 phút — *2 giờ*
- **File liên quan**: `apps/web/src/lib/api.ts`, `apps/web/src/app/page.tsx`
- **Việc cần làm**: Lưu thêm `refresh_token` khi đăng nhập. Trong hàm `apiFetch`, nếu gặp mã `401` thì tự gọi `POST /api/v1/auth/refresh` một lần để lấy `access_token` mới và gửi lại request cũ trước khi buộc người dùng đăng nhập lại (rất quan trọng khi giáo viên ngồi sửa slide lâu trên 1 tiếng).
- **Xong khi**: Xóa/làm hỏng `access_token` trong `localStorage` nhưng giữ `refresh_token`, bấm tải lại danh sách bài giảng vẫn hoạt động bình thường không bị văng ra trang đăng nhập.

### `[FE-02]` Chọn lại học liệu cũ đã tải lên mà không phải upload lại — *2.5 giờ*
- **File liên quan**: `apps/web/src/features/create-lecture/CreateLectureForm.tsx`, `apps/web/src/app/page.tsx`
- **Việc cần làm**: Tận dụng API `GET /api/v1/materials` đã có sẵn ở Backend để thêm tùy chọn *"Chọn từ tài liệu đã tải lên"* bên cạnh ô chọn file mới từ máy tính.
- **Xong khi**: Giáo viên có thể tạo 2 bài giảng khác nhau (ví dụ 1 bản tóm tắt ngắn, 1 bản chi tiết) từ cùng 1 file PDF đã tải lên trước đó mà không tốn thời gian upload và quét OCR lại.

### `[FE-03]` Hiển thị công thức toán KaTeX ngay trên khung xem trước Web — *2 giờ*
- **File liên quan**: `apps/web/package.json`, `apps/web/src/app/layout.tsx`, `apps/web/src/features/slide-studio/SlideStudio.tsx`
- **Việc cần làm**: Cài gói `katex` vào `@lecture/web`, nhúng CSS của KaTeX và truyền hàm `renderFormulaHtml` vào `<ResponsiveSlideViewport />` giống cách `apps/renderer` đang làm.
- **Xong khi**: Chọn môn Toán–Lý hoặc gõ thử `\frac{a^2 + b^2}{c}` vào ô Công thức toán trong màn hình Sửa từng Slide, khung xem trước 16:9 bên trái vẽ ra công thức toán đẹp ngay lập tức thay vì hiện chuỗi code LaTeX thô.

### `[FE-04]` Thêm thao tác Thêm / Xóa / Đổi thứ tự Slide trong Studio — *3 giờ*
- **File liên quan**: `apps/web/src/features/slide-studio/SlideStudio.tsx`
- **Việc cần làm**: Bổ sung 3 nút nhỏ trên thanh danh sách slide: `+ Thêm slide mới` (tạo trang mặc định ngay sau slide đang chọn), `Chuyển trái / phải` để đổi vị trí và `Xóa slide` (khóa nút xóa nếu bộ bài giảng chỉ còn 1 trang). Tự đánh lại `slide_number` từ `1..N` sau mỗi thao tác.
- **Xong khi**: Thêm/xóa/đổi chỗ slide trên trình duyệt mượt mà và bấm *Lưu & Cập nhật bản xuất* thành công qua kiểm tra schema của Backend.

### `[FE-05]` Hộp thoại xem Lịch sử sử dụng & Hoàn trả Credit — *2 giờ*
- **File liên quan**: `apps/web/src/features/top-bar/TopBar.tsx`, `apps/web/src/lib/api.ts`, tạo mới `apps/web/src/features/credits/CreditHistoryModal.tsx`
- **Việc cần làm**: Khi người dùng bấm vào huy hiệu số dư `credits` trên góc phải `TopBar`, mở bảng xem 50 giao dịch gần nhất từ `GET /api/v1/credits` (hiển thị rõ ngày giờ, tên bài giảng, số credit cộng/trừ và lý do hoàn tiền nếu có).
- **Xong khi**: Bấm vào số dư mở/đóng được bảng lịch sử ở cả hai chế độ nền Sáng và Tối, hỗ trợ bấm phím `Esc` để đóng.

### `[FE-06]` Nút Hủy kết nối & Tải lại trạng thái khi mất mạng giữa chừng — *1.5 giờ*
- **File liên quan**: `apps/web/src/app/page.tsx`, `apps/web/src/features/job-progress/JobProgressPanel.tsx`
- **Việc cần làm**: Trong `es.onerror` của `EventSource`, thay vì tắt trạng thái chờ ngay khi Wi-Fi chập chờn 1–2 giây, hãy thử gọi `GET /api/v1/lectures/{jobId}` kiểm tra trạng thái thực tế và tự nối lại luồng SSE tối đa 3 lần (cách nhau 3 giây) nếu job vẫn đang chạy.
- **Xong khi**: Tắt mạng tạm thời 2 giây hoặc F5 tải lại trang lúc job đang chạy ở mức 50%, màn hình tự bắt lại đúng tiến độ và dàn ý đã có thông qua sự kiện `snapshot`.

---

## Nhóm 3: Mở rộng Tính năng Xuất file & Xử lý Tài liệu lớn (`apps/api`)

### `[BE-06]` Xuất bài giảng ra file PowerPoint `.pptx` tải về máy — *4 giờ*
- **File liên quan**: Tạo mới `apps/api/app/media/pptx_exporter.py`, thêm route trong `apps/api/app/domains/lectures/router.py` và nút tải trong `SlideStudio.tsx`
- **Việc cần làm**: Dùng thư viện `python-pptx` (đã cài sẵn trong `pyproject.toml`) chuyển `SlideDeckSpec` thành file `.pptx` màn hình rộng 16:9: đổ đúng màu nền từ `theme`, tạo hộp tiêu đề, danh sách gạch đầu dòng / 2 cột, chèn ảnh minh họa và ghi `speaker_notes` vào đúng ô Notes của PowerPoint. Mở API `GET /api/v1/lectures/{job_id}/export.pptx`.
- **Xong khi**: Tải file `.pptx` về mở bằng PowerPoint hoặc LibreOffice Impress hiển thị đúng tiếng Việt, không tràn khung và thấy rõ phần ghi chú thuyết trình bên dưới.

### `[BE-07]` Nút tạo lại riêng Hình minh họa cho 1 Slide bất kỳ — *3 giờ*
- **File liên quan**: `apps/api/app/domains/lectures/router.py`, `apps/api/app/media/image_gen.py`, `SlideStudio.tsx`
- **Việc cần làm**: Đôi khi giáo viên ưng cả bài giảng nhưng muốn đổi hình minh họa ở Slide số 3. Thêm endpoint `POST /api/v1/lectures/{job_id}/slides/{slide_number}/regenerate-image` nhận `image_prompt` mới, trừ `2 credits` (`COST_IMAGE_PER_SLIDE`), gọi `ImageGenService`, lưu ảnh mới lên R2/MinIO và trả lại `image_url` cập nhật ngay cho khung xem trước.
- **Xong khi**: Sửa mô tả ảnh trong `SlideStudio` và bấm *Vẽ lại ảnh này*, khung 16:9 cập nhật ảnh mới trong vài giây mà không cần xuất lại cả bộ bài giảng.

### `[BE-08]` Đẩy bước quét OCR tài liệu PDF scan dày sang chạy nền — *3.5 giờ*
- **File liên quan**: `apps/api/app/domains/materials/models.py`, `router.py`, `apps/api/app/workers/lecture_jobs.py`
- **Việc cần làm**: Hiện tại `POST /materials/upload` xử lý OCR ngay trong HTTP request nên nếu gặp PDF scan 25–30 trang qua GPU thật có thể mất >45 giây dễ chạm ngưỡng timeout trình duyệt. Thêm cột trạng thái `indexing_status` (`processing` | `ready` | `failed`) cho `LearningMaterial`: với PDF có sẵn chữ hoặc file nhỏ thì xử lý ngay, còn PDF scan nhiều trang thì lưu file gốc lên R2 rồi đẩy sang ARQ worker quét OCR ngầm.
- **Xong khi**: Upload một file PDF scan nhiều trang trả về kết quả trong <2 giây và worker hoàn tất cập nhật `material_sections` ở chế độ chạy nền.

### `[BE-09]` Chỉ đọc lại TTS cho những Slide bị sửa lời thuyết minh — *2.5 giờ*
- **File liên quan**: `apps/api/app/workers/lecture_jobs.py`, `apps/api/app/media/slide_spec.py`
- **Việc cần làm**: Khi giáo viên chỉ sửa 1 câu ở Slide 2 rồi bấm *Lưu & Cập nhật bản xuất*, hiện tại `rerender_lecture_job` đang gọi TTS đọc lại toàn bộ các slide. Lưu thêm mã băm ngắn (SHA-256 của `narration_script + voice + speech_rate`) trên từng slide: slide nào không đổi lời đọc và đã có `audio_url` thì giữ nguyên file âm thanh cũ, chỉ gọi TTS cho đúng slide vừa sửa.
- **Xong khi**: Sửa 1 slide trong bài giảng 10 slide và bấm cập nhật lại: log worker xác nhận chỉ gọi `TTSService.synthesize` đúng 1 lần thay vì 10 lần.

### `[BE-10]` Dọn rác file trên R2/MinIO khi xóa Học liệu hoặc Bài giảng — *2 giờ*
- **File liên quan**: `apps/api/app/core/storage.py`, `apps/api/app/domains/materials/router.py`, `lectures/router.py`
- **Việc cần làm**: Bổ sung phương thức `delete_prefix(prefix: str)` vào `StorageProvider` (`S3StorageProvider` & `LocalStorageProvider`) và thêm 2 API `DELETE /api/v1/lectures/{job_id}` cùng `DELETE /api/v1/materials/{material_id}` để người dùng xóa bài cũ không dùng nữa, tránh phình dung lượng lưu trữ R2.
- **Xong khi**: Xóa một bài giảng làm sạch cả dòng dữ liệu trong PostgreSQL lẫn thư mục `lectures/{job_id}/` trên MinIO.

---

## Nhóm 4: Cắm Model AI Thật trên Runpod Serverless (`infra/runpod`)

### `[AI-01]` Thay hàm giả lập trong `tts_worker` bằng Model TTS tiếng Việt thật — *4 giờ*
- **File liên quan**: `infra/runpod/tts_worker/handler.py`, `infra/runpod/tts_worker/Dockerfile`
- **Việc cần làm**: Hiện tại hàm `_synthesize_pcm()` trong `tts_worker/handler.py` đang là khung mẫu trả mảng âm thanh rỗng (`np.zeros`). Tích hợp model TTS tiếng Việt đã chốt (khuyên dùng `VieNeu-TTS` hoặc `F5-TTS` / `Kokoro`), nạp trọng số sẵn vào image hoặc cache lúc khởi động ngoài hàm `handler`, hỗ trợ ánh xạ mã giọng (`vi-female-1`, `vi-male-1`, `en-female-1`) và hệ số tốc độ đọc `speed`.
- **Xong khi**: Build container `tts_worker` và gửi thử JSON `{"input": {"text": "Xin chào các bạn học sinh", "voice": "vi-female-1", "speed": 1.0}}` nhận về chuỗi `audio_base64` mở nghe rõ tiếng Việt tự nhiên.

### `[AI-02]` Chuẩn hóa xử lý ký hiệu Toán & Từ viết tắt trước khi đưa vào TTS — *2 giờ*
- **File liên quan**: Tạo mới `apps/api/app/media/tts_normalizer.py`, gọi trong `apps/api/app/media/tts.py`
- **Việc cần làm**: Dù prompt đã dặn LLM không viết LaTeX thô vào `narration_script`, đôi khi LLM hoặc chính giáo viên lúc gõ sửa tay vẫn viết `10%`, `Q*K^T`, `O(n log n)` hoặc để sót dấu `$...$`. Viết bộ lọc chuẩn hóa nhẹ (loại bỏ ký tự Markdown `*`, `#`, chuyển `%` → `phần trăm`, chuyển các ký hiệu toán cơ bản thành chữ đọc) trước khi gửi chuỗi sang `TTSService`.
- **Xong khi**: Có unit test kiểm tra các câu chứa ký tự Markdown/công thức phổ biến được làm sạch thành câu đọc trơn tru, không làm bộ đọc TTS bị vấp hoặc đọc ra tiếng ký tự lạ.

### `[AI-03]` Kiểm thử và tinh chỉnh Image Worker `FLUX.1-schnell` trên Runpod — *2.5 giờ*
- **File liên quan**: `infra/runpod/image_worker/handler.py`, `infra/runpod/image_worker/Dockerfile`
- **Việc cần làm**: Bổ sung xử lý bắt lỗi tràn VRAM (`torch.cuda.OutOfMemoryError` → tự `empty_cache()`), giới hạn kích thước tối đa `width/height <= 1280` để tránh request bất thường làm treo worker, và build image `--platform=linux/amd64` đẩy lên registry để test thực tế với `IMAGE_GEN_MOCK_MODE=false`.
- **Xong khi**: Worker trên Runpod Serverless (`ADA_24` / RTX 4090) trả về ảnh minh họa PNG rõ nét trong <5 giây ở trạng thái warm và tự tắt về 0 worker sau thời gian nghỉ.

### `[AI-04]` Chạy kiểm tra thực tế Endpoint `Qwen4-35B-A3B` cho cả Soạn bài lẫn Vision OCR — *3 giờ*
- **File liên quan**: `apps/api/app/domains/lectures/composer.py`, `apps/api/app/domains/materials/ocr.py`
- **Việc cần làm**: Khởi tạo endpoint vLLM `Qwen/Qwen4-35B-A3B` trên Runpod, tắt `LLM_MOCK_MODE=false` và `OCR_MOCK_MODE=false`, chạy thử với 3 tài liệu thật (1 bài Toán có công thức PDF scan, 1 bài Lập trình Python, 1 bài Kinh tế dài 15 trang). Bổ sung cơ chế thử lại 1 lần (`retry`) trong `composer.py` nếu LLM lỡ sinh JSON hơi lệch dấu ngoặc ở lần đầu.
- **Xong khi**: Cả 3 tài liệu thật chạy từ đầu đến cuối không gãy validate Pydantic `SlideDeckSpec` và chân mỗi slide ghi đúng trang nguồn của tài liệu.

---

## Nhóm 5: Đóng gói CI/CD & Đưa lên Server Production (`infra/` & DevOps)

### `[OPS-01]` Thiết lập GitHub Actions tự kiểm tra code mỗi khi mở Pull Request — *2 giờ*
- **File liên quan**: Tạo mới `.github/workflows/ci.yml`
- **Việc cần làm**: Tạo pipeline CI chạy tự động trên mỗi PR gồm 3 bước nhanh: (1) `uv run ruff check` & `pytest` cho `apps/api`, (2) `pnpm install --frozen-lockfile` + `pnpm typecheck` + `pnpm build:web` cho toàn monorepo TypeScript, (3) `docker compose config -q` kiểm tra file cấu hình Docker.
- **Xong khi**: Mở PR thử nghiệm thấy tích xanh CI chạy xong trong dưới 3 phút.

### `[OPS-02]` Viết script sao lưu PostgreSQL tự động lên Cloudflare R2 — *2 giờ*
- **File liên quan**: Tạo mới `infra/vps/backup-db.sh`, cập nhật `Makefile` và `spec/06-local-dev-and-deployment.md`
- **Việc cần làm**: Viết script gọn chạy `docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -Fc` nén bản sao lưu kèm ngày giờ, đẩy lên một prefix/bucket backup riêng trên R2 và tự xóa các bản cũ quá 14 ngày.
- **Xong khi**: Chạy thử lệnh backup và thử `pg_restore` phục hồi lại dữ liệu thành công trên container nháp.

### `[OPS-03]` Kiểm tra giới hạn RAM & Healthcheck cho toàn bộ dịch vụ Production — *2 giờ*
- **File liên quan**: `docker-compose.prod.yml`, `apps/api/app/main.py`
- **Việc cần làm**: Bổ sung `healthcheck` cho các service `api`, `renderer`, `web` trong `docker-compose.prod.yml` và cấu hình trần bộ nhớ (`mem_limit`) hợp lý (ví dụ giới hạn `renderer` ở mức `3.5g` trên VPS 8 GB RAM) để nếu một file video quá nặng làm Chromium phình bộ nhớ thì chỉ riêng container `renderer` tự khởi động lại chứ không kéo sập PostgreSQL hay API.
- **Xong khi**: Chạy `docker compose -f docker-compose.prod.yml ps` thấy toàn bộ các container đều lên trạng thái `(healthy)`.

### `[OPS-04]` Dựng môi trường Staging / Production thật và chạy nghiệm thu đầu–cuối — *3.5 giờ*
- **File liên quan**: `infra/vps/Caddyfile`, `.env` trên VPS
- **Việc cần làm**: Cấu hình bucket Cloudflare R2 kèm tên miền `assets.<domain>`, trỏ DNS về VPS, điền đủ khóa bí mật và URL 3 endpoint Runpod vào `.env`, chạy `make prod-up`. Kiểm tra chứng chỉ HTTPS tự động của Caddy, tốc độ stream SSE không bị đệm (nhờ `flush_interval -1`) và CORS khi phát video từ R2 trên cả Chrome, Safari lẫn điện thoại.
- **Xong khi**: Tạo tài khoản giáo viên thử nghiệm, tải tài liệu thật lên tạo ra cả bộ Slide HTML5, file `.pptx` và Video MP4 1080p phát mượt trên trình duyệt qua HTTPS.

---

## Gợi ý thứ tự chia việc theo tuần (Cho nhóm 2–3 người)

1. **Chặng 1 (Ổn định nền tảng)**: Một người làm `[BE-01]` → `[BE-02]` → `[BE-03]`, một người làm `[FE-01]` → `[FE-02]` → `[FE-03]`, song song dựng CI `[OPS-01]`.
2. **Chặng 2 (Nâng trải nghiệm giáo viên & Cắm AI thật)**: Backend làm `[BE-06]` (xuất PPTX) + `[BE-09]` (tối ưu đọc lại TTS); Frontend làm `[FE-04]` + `[FE-05]` + `[FE-06]`; mảng AI làm `[AI-01]` → `[AI-03]` → `[AI-04]`.
3. **Chặng 3 (Hoàn thiện tải lớn & Lên Server)**: Hoàn tất `[BE-04]`, `[BE-05]`, `[BE-07]`, `[BE-08]`, `[BE-10]` và chốt hạ tầng `[OPS-02]` → `[OPS-03]` → `[OPS-04]`.
