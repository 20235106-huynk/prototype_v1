# 01. Tổng Quan Kiến Trúc & Hạ Tầng

## 1. Hệ thống làm những việc gì?
Người dùng chính là **giáo viên**: slide để đứng lớp là kết quả chính, video gửi học sinh là nhánh tùy chọn. Luồng mục tiêu (chi tiết và trạng thái triển khai tại [11-user-flow.md](11-user-flow.md)):
1. Giáo viên nhập lớp, bài, thời lượng (hoặc chọn bài từ chương trình dạy `.xlsx`/`.docx`/`.pdf` đã nạp), tải lên tài liệu hoặc chọn nhiều ảnh chụp trang sách gộp thành một học liệu, rồi chọn khoảng trang cần dạy (`.pdf`, `.docx`, `.pptx`, bộ ảnh `.png`/`.jpg`/`.webp`, `.md`, `.txt`). Bài nháp được tự lưu sớm ngay từ bước này.
2. Backend bóc tách chữ (tự động quét OCR nền nếu gặp PDF scan dài hoặc bộ ảnh), chia tài liệu thành từng mục đánh mã `sec_01`, `sec_02`... kèm trang gốc.
3. Ngay khi chuyển sang bước dàn ý, tiến trình chạy nền (`worker`) gọi LLM đề xuất dàn ý (hoặc giáo viên tự viết dàn ý tay). **Giáo viên duyệt dàn ý** rồi worker mới soạn slide, kiểm tra chéo với tài liệu gốc và gắn hình có sẵn (hoặc dùng nút **Tạo nhanh** thu luôn 10 credit để chạy liền hai chặng). Chỗ thiếu hình để khung chờ; hình AI chỉ được tạo khi giáo viên bấm. Tiến độ được đẩy về trình duyệt qua **SSE**.
4. Giáo viên sửa slide trên web (xem trước khung 16:9 tức thì, chỉ khóa đúng slide đang tạo hình/viết lại lẻ), sau đó **trình chiếu hoặc tải PowerPoint** để đứng lớp.
5. Nếu cần gửi học sinh: worker viết lời đọc từ chữ và thông số hình khoa học trên slide đã duyệt, giáo viên duyệt lời đọc, hệ thống đọc giọng (TTS), xuất **video MP4** qua Remotion và tạo link chia sẻ kèm mục lục từng phần.

> Backend của bước 1–4 đã chạy. Bước 5 đã có lời đọc, video và API link chia sẻ; trang xem cho học sinh làm ở `PR-FE-15` trong [10-implementation-tasks.md](10-implementation-tasks.md). Quét OCR nền cho PDF scan dài làm ở `PR-PIPE-02`.

---

## 2. Sơ đồ các thành phần

Chúng ta tách phần ứng dụng web chạy thường trực trên **CPU VPS** khỏi phần chạy model AI nặng trên **Runpod Serverless GPU** (chỉ tính tiền theo giây khi có job):

```mermaid
flowchart TB
    User["Trình duyệt (Giáo viên / Admin)"]

    subgraph VPS["CPU VPS (4–8 vCPU · 8–16 GB RAM)"]
        Caddy["Caddy 2 (HTTPS tự động + chuyển tiếp SSE)"]
        Web["apps/web — Next.js 15 (:3000)"]
        API["apps/api — FastAPI + SQLAdmin (:8000)"]
        Worker["apps/api — ARQ Worker chạy nền"]
        Renderer["apps/renderer — Remotion + Chromium (:4000)"]
        PG[("PostgreSQL 16 + pgvector")]
        Redis[("Redis 7 (Hàng đợi job + kênh SSE)")]
    end

    subgraph Shared["packages/design-system"]
        DS["Bảng màu themes.json + Kiểu dữ liệu + SlideCanvas.tsx"]
    end

    subgraph Storage["Lưu trữ file (S3 API)"]
        R2[("Cloudflare R2 (Server) / MinIO (Local)")]
    end

    subgraph Runpod["Runpod Serverless GPU (Scale-to-zero)"]
        LLM["1. Qwen4-35B-A3B-FP8 (Soạn bài + đọc ảnh OCR)"]
        IMG["2. FLUX.2-klein-4B (Vẽ hình minh họa)"]
        TTS["3. Vietnamese TTS (Đọc lời giảng)"]
    end

    DS -.-> Web
    DS -.-> Renderer
    DS -.-> API

    User -->|HTTPS / SSE| Caddy
    Caddy --> Web
    Caddy -->|/api/*, /admin, /docs| API
    API <--> PG
    API <--> Redis
    API -->|Lưu file gốc| R2
    API -->|OCR trang scan/ảnh| LLM
    Redis -->|Nhận job| Worker
    Worker <--> PG
    Worker -->|Bắn sự kiện tiến độ| Redis
    Worker -->|Lên dàn ý & soạn slide| LLM
    Worker -->|Tối đa 3 yêu cầu song song| IMG
    Worker -->|Tối đa 3 yêu cầu song song| TTS
    Worker -->|POST /render-video| Renderer
    Worker -->|Lưu HTML5, PNG, WAV, MP4| R2
    Renderer -->|Tải ảnh & âm thanh của slide| R2
    User -.->|Xem Slide & phát Video trực tiếp| R2
    Student["Học sinh (link chia sẻ, không cần tài khoản)"] -->|HTTPS| Caddy
    Student -.->|Phát Video qua URL có hạn| R2
```

---

## 3. Tổ chức thư mục theo hướng dễ tìm, dễ sửa

Thay vì gom tất cả model vào một chỗ, tất cả router vào một chỗ khiến mỗi lần sửa một tính năng phải mở 5–6 thư mục khác nhau, code trong `apps/api/app/` và `apps/web/src/` được gom theo đúng mảng chức năng:

- **`packages/design-system/`**: Chứa những gì cả Web lẫn trình xuất Video đều cần dùng (`tokens/`, `types/`, `components/SlideCanvas.tsx`). Nhờ gói này mà slide hiển thị trên trình duyệt lúc giáo viên đang gõ sửa giống hệt khung hình trong file MP4.
- **`apps/api/app/core/`**: Chỉ chứa phần hạ tầng dùng chung (`config.py`, `database.py`, `redis.py`, `security.py`, `storage.py`, `runpod.py`).
- **`apps/api/app/domains/`**: Chứa 5 mảng nghiệp vụ chính (`auth/`, `credits/`, `materials/`, `curricula/`, `lectures/`). Sẽ thêm `elements/` (kho hình, `PR-LIB-02`). Cần sửa gì về học liệu hay OCR thì chỉ cần mở đúng thư mục `domains/materials/`.
- **`apps/api/app/media/`**: Toàn bộ các bước biến dữ liệu JSON của bài giảng thành hình ảnh (`image_gen.py`), âm thanh (`tts.py`), trang trình chiếu (`slide_renderer.py`) và video (`remotion_client.py`, `ffmpeg_fallback.py`).
- **`apps/web/src/`**: Tách gọn thành `ui/` (các thành phần giao diện nhỏ không dính tới nghiệp vụ) và `features/` (6 khu vực thực tế xuất hiện trên màn hình: `top-bar`, `auth`, `create-lecture`, `subject-packs`, `job-progress`, `slide-studio`).

---

## 4. Ba điểm kỹ thuật giúp hệ thống chạy bền trên VPS nhỏ

1. **Khóa số lượng Chromium chạy cùng lúc (`REMOTION_MAX_CONCURRENCY=1`)**:
   Remotion dùng trình duyệt Chromium ngầm để vẽ từng frame 1080p, mỗi lượt ngốn khoảng 1.2–2 GB RAM. Trong [server.ts](../apps/renderer/src/server.ts), chúng ta đặt hàng đợi nội bộ cho chạy tuần tự từng video (và truyền thẳng file MP4 từ ổ cứng qua stream thay vì nhét cả file vào RAM), nhờ vậy VPS 8 GB RAM không bao giờ bị sập vì hết bộ nhớ.
   Khi giáo viên bấm **Dừng**, API gọi `DELETE /renders/:id` của renderer (`id` là mã lần chạy, cùng token với `POST /render-video`). Renderer bỏ video và trả `{"was_waiting": true}` nếu video còn xếp hàng, lúc đó API hoàn đủ credit nếu lần chạy chưa đọc giọng mới; đang dựng dở thì trả `false`. Không có video đó thì `404`.
2. **Gọi tạo ảnh và đọc giọng song song có kiểm soát (`MAX_MEDIA_CONCURRENCY=3`)**:
   Trong [workers/runs/](../apps/api/app/workers/runs/), worker dùng `asyncio.Semaphore(3)` để tạo 3 ảnh hoặc 3 đoạn âm thanh cùng lúc thay vì chờ từng slide một, giúp thời gian chờ giảm hơn một nửa mà vẫn an toàn cho hạn mức Runpod.
3. **Phương án dự phòng bằng FFmpeg**:
   Nếu container `renderer` gặp trục trặc hoặc bạn muốn chạy chế độ siêu nhẹ (`RENDERER_ENGINE=ffmpeg_pillow`), worker tự chuyển sang ghép ảnh PNG 1280×720 với file âm thanh WAV bằng `FFmpeg` ([ffmpeg_fallback.py](../apps/api/app/media/ffmpeg_fallback.py)) để người dùng vẫn nhận được video bài giảng bình thường.

---

## 5. Chọn cấu hình máy chủ và GPU gợi ý

| Nhu cầu sử dụng | Cấu hình CPU VPS | GPU trên Runpod Serverless (`workers_min=0`) |
| :--- | :--- | :--- |
| **Chạy thử nghiệm / nhóm nhỏ (10–30 người)** | **4 vCPU · 8 GB RAM · 80 GB SSD** (Hetzner CPX31 hoặc DigitalOcean Singapore), đặt `REMOTION_MAX_CONCURRENCY=1` | • **LLM + OCR**: `Qwen/Qwen4-35B-A3B-FP8` trên L40S (48 GB, cần chạy thử) hoặc H100 (80 GB)<br>• **Ảnh**: `FLUX.2-klein-4B` trên RTX 4090 / L4 (24 GB)<br>• **Giọng đọc**: `VieNeu-TTS-v3-Turbo` trên A4000 / L4 (16–24 GB) |
| **Quy mô lớp học / trường (50–200 người)** | **8 vCPU · 16 GB RAM · 160 GB SSD**, tăng `REMOTION_MAX_CONCURRENCY=2..3` | Giữ `workers_min=0`, tăng `workers_max=3..5` cho từng endpoint |
