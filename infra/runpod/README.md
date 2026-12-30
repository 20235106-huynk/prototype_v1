# Giọng đọc trên Runpod Serverless GPU

Chỉ giọng đọc (TTS) chạy trên Runpod. LLM, OCR và tạo hình gọi API của nhà cung cấp, xem [ADR 009](../../spec/decisions/009-hosted-llm-and-image-api.md).

Tạo endpoint với **Secure Cloud**, bật **FlashBoot**, `--workers-min 0` để không tốn tiền lúc nhàn rỗi.

> **Image build sẵn**: GitHub Actions (`.github/workflows/runpod-workers.yml`) build, kiểm tra và push worker lên `ghcr.io/20235106-huynk/lecture-tts-worker`, tag là mã commit đầy đủ. Dùng image này thì không cần build trên máy. Package phải để public thì Runpod mới tải được mà không cần đăng nhập.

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
