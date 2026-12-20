# Triển khai 3 AI Endpoint trên Runpod Serverless GPU

Kiến trúc chuẩn tách 3 model AI thành **3 Runpod Serverless Endpoint** độc lập (chọn **Secure Cloud**, bật **FlashBoot**, `--workers-min 0` để **scale-to-zero** không tốn tiền lúc nhàn rỗi).

## 1. LLM Endpoint — `Qwen/Qwen4-35B-A3B` (vLLM OpenAI-compatible)
- **Lý do chọn**: MoE 35B tổng / 3B kích hoạt (streaming rất nhanh), hỗ trợ đa phương thức (Vision-Language), Apache 2.0, chạy gọn trên 1 GPU đơn.
- **GPU Pool khuyến nghị**: `ADA_48_PRO` (L40S 48GB) → dự phòng `AMPERE_48` (A40/A6000 48GB). *(Hoặc `ADA_32_PRO` RTX 5090 / `ADA_24` RTX 4090 nếu dùng bản quant 4-bit AWQ/FP4).*
- **Cách tạo nhanh trên Runpod**:
  - Dùng template **Runpod vLLM Worker** (hoặc Load-Balanced vLLM image) với biến môi trường:
    - `MODEL_NAME=Qwen/Qwen4-35B-A3B`
    - `MAX_MODEL_LEN=32768`
    - `ENABLE_AUTO_TOOL_CHOICE=true`
  - Bật **Cached Models** cho `Qwen/Qwen4-35B-A3B` để giảm cold start.
  - Điền vào `.env` trên VPS:
    ```env
    LLM_MOCK_MODE=false
    LLM_BASE_URL="https://api.runpod.ai/v2/<LLM_ENDPOINT_ID>/openai/v1"
    LLM_MODEL="Qwen/Qwen4-35B-A3B"
    ```

> Nếu bạn muốn dùng **DeepSeek-V4.1-Flash** (763B tổng, cần 614+ GB VRAM), hãy gọi qua API của hãng/OpenRouter bằng cách đổi `LLM_BASE_URL` và `LLM_API_KEY` thay vì tự host trên Serverless.

## 2. Image Generation Endpoint — `FLUX.1-schnell`
- **GPU Pool khuyến nghị**: `ADA_24` (RTX 4090 24GB) → dự phòng `AMPERE_24` (L4/A5000 24GB).
- Build & push image (luôn dùng `--platform=linux/amd64` và pin version tag):
  ```bash
  docker build --platform=linux/amd64 -t <docker-user>/lecture-flux-worker:v1.0.0 ./infra/runpod/image_worker
  docker push <docker-user>/lecture-flux-worker:v1.0.0
  ```
- Tạo template & endpoint (không pin datacenter cố định để tránh bị throttled):
  ```bash
  runpodctl template create --name lecture-flux-v1 --serverless \
    --image <docker-user>/lecture-flux-worker:v1.0.0 --container-disk-in-gb 30 \
    --env '{"IMAGE_MODEL_ID":"black-forest-labs/FLUX.1-schnell"}'

  runpodctl serverless create --template-id <TEMPLATE_ID> --name lecture-image-gen \
    --gpu-id "NVIDIA GeForce RTX 4090" --workers-min 0 --workers-max 3
  ```
- Điền vào `.env`:
  ```env
  IMAGE_GEN_MOCK_MODE=false
  IMAGE_GEN_PROVIDER="runpod_queue"
  IMAGE_GEN_BASE_URL="https://api.runpod.ai/v2/<IMAGE_ENDPOINT_ID>"
  ```

## 3. TTS Endpoint — Vietnamese TTS (`F5-TTS` / `Kokoro` / `VieNeu-TTS`)
- **GPU Pool khuyến nghị**: `AMPERE_16` (A4000 / RTX 4000 Ada 16GB) → dự phòng `AMPERE_24` (L4 24GB).
- Cắm model TTS tiếng Việt bạn chọn vào `_synthesize_pcm()` trong `infra/runpod/tts_worker/handler.py`, build & push:
  ```bash
  docker build --platform=linux/amd64 -t <docker-user>/lecture-tts-worker:v1.0.0 ./infra/runpod/tts_worker
  docker push <docker-user>/lecture-tts-worker:v1.0.0
  ```
- Tạo endpoint tương tự với `--workers-min 0 --workers-max 3` rồi điền vào `.env`:
  ```env
  TTS_MOCK_MODE=false
  TTS_PROVIDER="runpod_queue"
  TTS_BASE_URL="https://api.runpod.ai/v2/<TTS_ENDPOINT_ID>"
  ```
