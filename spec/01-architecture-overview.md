# 01. Tổng Quan Kiến Trúc & Hạ Tầng

## 1. Hệ thống làm những việc gì?
Luồng công việc chính từ góc nhìn người dùng rất thẳng:
1. Người dùng tải lên tài liệu dạy/học (`.pdf`, `.docx`, `.pptx`, ảnh chụp trang sách, `.md`, `.txt`).
2. Backend bóc tách chữ (tự động quét OCR nếu gặp trang PDF scan hoặc ảnh), chia tài liệu thành từng mục đánh mã `sec_01`, `sec_02`... kèm trang gốc.
3. Tiến trình chạy nền (`worker`) gọi LLM lên dàn ý, soạn nội dung từng phần theo đúng đặc thù môn học và kiểm tra chéo với tài liệu gốc, đồng thời đẩy tiến độ trực tiếp về trình duyệt qua **SSE**.
4. Hệ thống tạo hình minh họa, dựng bộ slide HTML5 tương tác, đọc lời thuyết minh (TTS) và xuất thành **video MP4** qua dịch vụ Remotion.
5. Sau khi xong, người dùng có thể sửa lại trực tiếp từng dòng chữ, công thức hay lời đọc ngay trên web (xem trước khung 16:9 tức thì) rồi bấm xuất lại video mà không phải chạy lại bước soạn nội dung AI.

---

## 2. Sơ đồ các thành phần

Chúng ta tách phần ứng dụng web chạy thường trực trên **CPU VPS** khỏi phần chạy model AI nặng trên **Runpod Serverless GPU** (chỉ tính tiền theo giây khi có job):

```mermaid
flowchart TB
    User["Trình duyệt (Giáo viên / Học viên / Admin)"]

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
        LLM["1. Qwen4-35B-A3B (Soạn bài + đọc ảnh OCR)"]
        IMG["2. FLUX.1-schnell (Vẽ hình minh họa)"]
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
```

---

## 3. Tổ chức thư mục theo hướng dễ tìm, dễ sửa

Thay vì gom tất cả model vào một chỗ, tất cả router vào một chỗ khiến mỗi lần sửa một tính năng phải mở 5–6 thư mục khác nhau, code trong `apps/api/app/` và `apps/web/src/` được gom theo đúng mảng chức năng:

- **`packages/design-system/`**: Chứa những gì cả Web lẫn trình xuất Video đều cần dùng (`tokens/`, `types/`, `components/SlideCanvas.tsx`). Nhờ gói này mà slide hiển thị trên trình duyệt lúc giáo viên đang gõ sửa giống hệt khung hình trong file MP4.
- **`apps/api/app/core/`**: Chỉ chứa phần hạ tầng dùng chung (`config.py`, `database.py`, `redis.py`, `security.py`, `storage.py`, `runpod.py`).
- **`apps/api/app/domains/`**: Chứa 4 mảng nghiệp vụ chính (`auth/`, `credits/`, `materials/`, `lectures/`). Cần sửa gì về học liệu hay OCR thì chỉ cần mở đúng thư mục `domains/materials/`.
- **`apps/api/app/media/`**: Toàn bộ các bước biến dữ liệu JSON của bài giảng thành hình ảnh (`image_gen.py`), âm thanh (`tts.py`), trang trình chiếu (`slide_renderer.py`) và video (`remotion_client.py`, `ffmpeg_fallback.py`).
- **`apps/web/src/`**: Tách gọn thành `ui/` (các thành phần giao diện nhỏ không dính tới nghiệp vụ) và `features/` (6 khu vực thực tế xuất hiện trên màn hình: `top-bar`, `auth`, `create-lecture`, `subject-packs`, `job-progress`, `slide-studio`).

---

## 4. Ba điểm kỹ thuật giúp hệ thống chạy bền trên VPS nhỏ

1. **Khóa số lượng Chromium chạy cùng lúc (`REMOTION_MAX_CONCURRENCY=1`)**:
   Remotion dùng trình duyệt Chromium ngầm để vẽ từng frame 1080p, mỗi lượt ngốn khoảng 1.2–2 GB RAM. Trong [server.ts](../apps/renderer/src/server.ts), chúng ta đặt hàng đợi nội bộ cho chạy tuần tự từng video (và truyền thẳng file MP4 từ ổ cứng qua stream thay vì nhét cả file vào RAM), nhờ vậy VPS 8 GB RAM không bao giờ bị sập vì hết bộ nhớ.
2. **Gọi tạo ảnh và đọc giọng song song có kiểm soát (`MAX_MEDIA_CONCURRENCY=3`)**:
   Trong [lecture_jobs.py](../apps/api/app/workers/lecture_jobs.py), worker dùng `asyncio.Semaphore(3)` để tạo 3 ảnh hoặc 3 đoạn âm thanh cùng lúc thay vì chờ từng slide một, giúp thời gian chờ giảm hơn một nửa mà vẫn an toàn cho hạn mức Runpod.
3. **Phương án dự phòng bằng FFmpeg**:
   Nếu container `renderer` gặp trục trặc hoặc bạn muốn chạy chế độ siêu nhẹ (`RENDERER_ENGINE=ffmpeg_pillow`), worker tự chuyển sang ghép ảnh PNG 1280×720 với file âm thanh WAV bằng `FFmpeg` ([ffmpeg_fallback.py](../apps/api/app/media/ffmpeg_fallback.py)) để người dùng vẫn nhận được video bài giảng bình thường.

---

## 5. Chọn cấu hình máy chủ và GPU gợi ý

| Nhu cầu sử dụng | Cấu hình CPU VPS | GPU trên Runpod Serverless (`workers_min=0`) |
| :--- | :--- | :--- |
| **Chạy thử nghiệm / nhóm nhỏ (10–30 người)** | **4 vCPU · 8 GB RAM · 80 GB SSD** (Hetzner CPX31 hoặc DigitalOcean Singapore), đặt `REMOTION_MAX_CONCURRENCY=1` | • **LLM + OCR**: `Qwen/Qwen4-35B-A3B` trên L40S / A40 (48 GB)<br>• **Ảnh**: `FLUX.1-schnell` trên RTX 4090 / L4 (24 GB)<br>• **Giọng đọc**: TTS tiếng Việt trên A4000 / L4 (16–24 GB) |
| **Quy mô lớp học / trường (50–200 người)** | **8 vCPU · 16 GB RAM · 160 GB SSD**, tăng `REMOTION_MAX_CONCURRENCY=2..3` | Giữ `workers_min=0`, tăng `workers_max=3..5` cho từng endpoint |
