# Triển khai 3 AI Endpoint trên Runpod Serverless GPU

Kiến trúc chuẩn tách 3 model AI thành **3 Runpod Serverless Endpoint** độc lập (chọn **Secure Cloud**, bật **FlashBoot**, `--workers-min 0` để **scale-to-zero** không tốn tiền lúc nhàn rỗi).

> Lý do chọn từng model: [ADR 007](../../spec/decisions/007-ai-model-choices.md). Các model này **chưa được chạy thử trên Runpod**; việc nghiệm thu nằm ở các thẻ sau (`PR-AI-03`, `PR-AI-06` và phần chạy thử GPU của worker hình).
>
> Code `image_worker` đã đổi sang `Flux2KleinPipeline` (`black-forest-labs/FLUX.2-klein-4B`), nhưng **CHƯA được chạy thử trên GPU thật**. Giữ `IMAGE_GEN_ENABLED=false` trên server tới khi nghiệm thu xong trên GPU.

> **Image build sẵn**: GitHub Actions (`.github/workflows/runpod-workers.yml`) build, kiểm tra và push ba worker lên `ghcr.io/20235106-huynk/lecture-llm-worker`, `ghcr.io/20235106-huynk/lecture-flux-worker` và `ghcr.io/20235106-huynk/lecture-tts-worker`, tag là mã commit đầy đủ. Dùng các image này cho `--image` thì không cần build trên máy. Cả ba package phải để public thì Runpod mới tải được mà không cần đăng nhập.

## 1. LLM Endpoint — `Qwen/Qwen4-35B-A3B-FP8` (vLLM OpenAI-compatible)
- **Lý do chọn**: MoE 35B tổng / 3B kích hoạt (streaming rất nhanh), hỗ trợ đa phương thức (Vision-Language), Apache 2.0, chạy gọn trên 1 GPU đơn.
- **Bộ nhớ cần có**: bản FP8 chiếm 39,7 GB VRAM và thêm 20,5 GB RAM máy chủ cho bảng N-gram ([hướng dẫn của vLLM](https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B)). Bản gốc BF16 cần 72,7 GB VRAM nên không vừa card 48 GB.
- **GPU Pool khuyến nghị**: thử `ADA_48_PRO` (L40S 48GB) trước. Card này vừa về lý thuyết nhưng khá sát và không có trong danh sách của vLLM; nếu tràn VRAM thì chuyển sang `ADA_80_PRO` (H100 80GB). Không dùng A40/A6000 đời Ampere vì không hỗ trợ FP8 bằng phần cứng.
- **Cách tạo nhanh trên Runpod**:
  - Dùng image `lecture-llm-worker`, endpoint kiểu **Queue**, với biến môi trường:
    - `MODEL_NAME=Qwen/Qwen4-35B-A3B-FP8`
    - `MAX_MODEL_LEN=32768`
    - `ENABLE_AUTO_TOOL_CHOICE=true`
    - `TOOL_CALL_PARSER=qwen4`
    - `REASONING_PARSER=qwen4`
  - Cần vLLM `0.36.0` trở lên. Ngày 30/12/2026, template vLLM có sẵn của Runpod (`v2.33.1`) mới có `0.35.0`, nên dự án tự build cùng worker đó với `0.36.0` (phiên bản ghim trong `runpod-workers.yml`). Không dùng endpoint kiểu Load Balancer: không có hàng đợi, yêu cầu đến lúc GPU đang khởi động sẽ bị lỗi.
  - Bật **Cached Models** để giảm cold start: điền `Qwen/Qwen4-35B-A3B-FP8` vào ô **Model** khi tạo endpoint. Chỉ đặt `MODEL_NAME` thì chưa bật cache. Mỗi endpoint chỉ gắn được một model.
  - Bật **FlashBoot**, đặt **Idle timeout = 60 giây** và **workers min = 0**. Worker còn sống thêm 60 giây sau mỗi lần gọi (vẫn tính tiền), đủ cho giáo viên chuyển từ bước tải tài liệu sang soạn dàn ý mà không gặp cold start. 60 giây là ước tính, đo lại ở `PR-AI-06`. Backend không ping GPU.
  - **Lúc demo**: tạm đặt **workers min = 1** để có 1 worker luôn bật, demo xong trả về **0** ngay vì worker này tính tiền liên tục.
  - Điền vào `.env` trên VPS:
    ```env
    LLM_MOCK_MODE=false
    LLM_BASE_URL="https://api.runpod.ai/v2/<LLM_ENDPOINT_ID>/openai/v1"
    LLM_MODEL="Qwen/Qwen4-35B-A3B-FP8"
    ```
- **Thử model thật** (**CHƯA chạy lần nào**):
  - Cần PostgreSQL đã migrate (script chạy trong một giao dịch luôn rollback nên không để lại dữ liệu). Đặt `LLM_MOCK_MODE=false`, `OCR_MOCK_MODE=false` và `LLM_BASE_URL` thật trong `.env`.
  - Lệnh chạy:
    ```bash
    cd apps/api && uv run python -m scripts.verify_live_llm --out /tmp/live-llm-report
    ```
  - Cách đọc báo cáo trong thư mục `--out`:
    - `summary.md`: bảng tóm tắt từng bài (số slide, trích nguồn đúng/tổng, mã bịa, hình đúng/cần có, số slide `needs_review`, thời gian, token vào/ra), kết quả OCR (`has_formula`), khoảng rảnh dài nhất (để đối chiếu idle timeout 60 giây) và thời gian lần gọi đầu tiên (gồm cold start).
    - `ocr.json` và `<tên>.json`: chi tiết từng lần gọi LLM, thông số hình thiếu/thừa và toàn bộ dàn ý, slide sinh ra.
  - Ghi lại VRAM, RAM và cold start từ trang Runpod vào bảng sau khi chạy thử:

    | GPU | VRAM | RAM | Cold start | Thời gian mỗi bài |
    |---|---|---|---|---|
    | | | | | |

  - Sau khi thử xong, nhớ đưa `workers min` về **0** ngay để không bị tính tiền liên tục.

> Nếu bạn muốn dùng **DeepSeek-V4.1-Flash** (763B tổng, cần 614+ GB VRAM), hãy gọi qua API của hãng/OpenRouter bằng cách đổi `LLM_BASE_URL` và `LLM_API_KEY` thay vì tự host trên Serverless.

## 2. Image Generation Endpoint — `FLUX.2-klein-4B`
- **Tách nền**: gửi `"transparent_bg": true` thì worker trả PNG `RGBA`; tách nền lỗi thì job thất bại. Image build trước khi có cờ này bỏ qua nó và trả ảnh còn nền, khi đó backend báo lỗi: hãy đổi endpoint sang image mới. Model là [`BiRefNet_lite`](https://huggingface.co/ZhengPeng7/BiRefNet_lite) (MIT), đóng sẵn trong image (khoảng 180 MB). **Chưa chạy thử trên GPU**.
- **Bộ nhớ cần có**: khoảng 13 GB VRAM cho model vẽ hình, thêm khoảng 2 GB khi tách nền (số của [tác giả BiRefNet](https://github.com/ZhengPeng7/BiRefNet), FP16, 1024×1024). `FLUX.1-schnell` cũ nặng khoảng 33,5 GB nên không nạp hết được lên card 24 GB.
- **Phiên bản CUDA**: chọn máy hỗ trợ CUDA 12.8 trở lên, vì base image dùng CUDA 12.8.1.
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
    --env '{"IMAGE_MODEL_ID":"black-forest-labs/FLUX.2-klein-4B"}'

  runpodctl serverless create --template-id <TEMPLATE_ID> --name lecture-image-gen \
    --gpu-id "NVIDIA GeForce RTX 4090" --min-cuda-version 12.8 \
    --model-reference https://huggingface.co/black-forest-labs/FLUX.2-klein-4B:main \
    --workers-min 0 --workers-max 3
  ```
- Điền vào `.env`:
  ```env
  IMAGE_GEN_MOCK_MODE=false
  IMAGE_GEN_PROVIDER="runpod_queue"
  IMAGE_GEN_BASE_URL="https://api.runpod.ai/v2/<IMAGE_ENDPOINT_ID>"
  ```

## 3. TTS Endpoint — `VieNeu-TTS-v3-Turbo`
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
- Tạo endpoint tương tự với `--min-cuda-version 12.8 --workers-min 0 --workers-max 3` rồi điền vào `.env`:
  ```env
  TTS_MOCK_MODE=false
  TTS_PROVIDER="runpod_queue"
  TTS_BASE_URL="https://api.runpod.ai/v2/<TTS_ENDPOINT_ID>"
  ```
