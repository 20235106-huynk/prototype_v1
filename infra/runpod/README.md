# Worker chạy trên Runpod Serverless GPU

Giọng đọc (TTS) và đọc chữ trong sách (OCR) chạy trên Runpod. LLM và tạo hình gọi API của nhà cung cấp, xem [ADR 009](../../spec/decisions/009-hosted-llm-and-image-api.md) và [ADR 010](../../spec/decisions/010-paddleocr-vl-for-ocr.md).

Tạo endpoint với **Secure Cloud**, bật **FlashBoot**, `--workers-min 0` để không tốn tiền lúc nhàn rỗi.

> **Image build sẵn**: GitHub Actions (`.github/workflows/runpod-workers.yml`) build, kiểm tra và push worker lên `ghcr.io/20235106-huynk/lecture-tts-worker` và `ghcr.io/20235106-huynk/lecture-ocr-worker`, tag là mã commit đầy đủ. Dùng image này thì không cần build trên máy. Package phải để public thì Runpod mới tải được mà không cần đăng nhập.

## TTS Endpoint — `VieNeu-TTS-v3-Turbo`
- **Model**: [`pnnbao-ump/VieNeu-TTS-v3-Turbo`](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo), âm thanh 48 kHz, 23 giọng ba miền, đọc xen Anh–Việt, Apache 2.0. Dự phòng: `openbmb/VoxCPM2` (Apache 2.0, khoảng 8 GB VRAM). Không dùng `F5-TTS` vì giấy phép cấm dùng thương mại.
- **Phiên bản CUDA**: chọn máy hỗ trợ CUDA 12.8 trở lên.
- **GPU Pool khuyến nghị**: `AMPERE_16` (A4000 / RTX 4000 Ada 16GB) → dự phòng `AMPERE_24` (L4 24GB).
- **Trọng số**: đóng sẵn trong image (khoảng 360 MB, ghim phiên bản trong `Dockerfile`), không cần bật Cached Models.
- **Giọng đọc**: đổi trong bảng `VOICES` của `infra/runpod/tts_worker/handler.py`.

  | Mã giọng | Giọng VieNeu |
  |---|---|
  | `vi-female-1` | Ngọc Huyền (nữ, miền Bắc) |
  | `vi-male-1` | Minh Quân (nam, miền Bắc) |
  | `vi-female-2` | Thùy Dung (nữ, miền Nam) |
  | `en-female-1` | Mai Anh (nữ, đọc được tiếng Anh nhưng là giọng Việt) |
- **Độ dài**: đã thử trả về 121 giây âm thanh (15,5 MB) qua `/run` mà không lỗi.
- **Cold start** (RTX A4500, ngày 2026-12-23): bật **FlashBoot** khi tạo endpoint.

  | Trường hợp | Thời gian chờ |
  |---|---|
  | Máy chưa có image, phải tải hơn 10 GB | khoảng 4,5 phút |
  | Máy đã có image, tắt FlashBoot | 16–18 giây |
  | Máy đã có image, bật FlashBoot, worker vừa tắt dưới 1 phút | khoảng 2 giây |
- Build & push:
  ```bash
  docker build --platform=linux/amd64 -t <docker-user>/lecture-tts-worker:v1.0.0 ./infra/runpod/tts_worker
  docker push <docker-user>/lecture-tts-worker:v1.0.0
  ```
- Tạo endpoint với CUDA tối thiểu 12.8, workers min 0, workers max 3, FlashBoot bật, rồi điền vào `.env`:
  ```env
  TTS_MOCK_MODE=false
  TTS_PROVIDER="runpod_queue"
  TTS_BASE_URL="https://api.runpod.ai/v2/<TTS_ENDPOINT_ID>"
  ```

## OCR Endpoint — `PaddleOCR-VL-1.8`
- **Model**: [`PaddlePaddle/PaddleOCR-VL-1.8`](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8) đọc chữ, công thức và bảng; [`PP-DocLayoutV4`](https://huggingface.co/PaddlePaddle/PP-DocLayoutV4) tìm các khối trên trang. Cả hai Apache 2.0, trọng số đóng sẵn trong image.
- **Phiên bản CUDA**: chọn máy hỗ trợ CUDA 12.9 trở lên.
- **GPU Pool khuyến nghị**: `AMPERE_16` (16 GB) → dự phòng `AMPERE_24` (24 GB).
- **Workers max 1**: các trang xếp hàng ở một máy đã nóng nhanh hơn chờ thêm máy khởi động nguội.
- **Đầu vào**: `{"image_base64": "...", "mime_type": "image/png"}`. **Đầu ra**: `{"markdown": "..."}`; trang không có chữ thì `markdown` rỗng.
- **Tốc độ** (Colab T4, 2 vCPU, ngày 2026-12-30): khởi động khoảng 70 giây, sau đó 6–7 giây mỗi trang. Chưa đo trên Runpod.
- **Đổi sang đọc nhanh hơn**: bỏ `--enforce-eager` trong `handler.py` thì còn 4–5 giây mỗi trang nhưng khởi động mất 2–3 phút.
- Tạo endpoint với CUDA tối thiểu 12.9, workers min 0, workers max 1, FlashBoot bật, rồi điền vào `.env`:
  ```env
  OCR_MOCK_MODE=false
  OCR_PROVIDER="runpod_queue"
  OCR_BASE_URL="https://api.runpod.ai/v2/<OCR_ENDPOINT_ID>"
  ```
