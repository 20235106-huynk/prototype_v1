# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-ocr-worker:v1.0.0 .
# Bản CUDA 12.9: bản mới hơn của vLLM đòi driver mà nhiều máy Runpod chưa có.
FROM vllm/vllm-openai:v0.32.0-x86_64-cu129

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.17 /uv /usr/local/bin/uv

# PaddleOCR nằm riêng để không đổi phiên bản thư viện của vLLM. Nó dò bố cục trang bằng ONNX
# trên CPU, phần đọc chữ do vLLM chạy trên GPU, nên không cần cài PaddlePaddle.
RUN uv venv --python 3.12 /app/venv \
    && uv pip install --no-cache --python /app/venv/bin/python \
        "runpod~=1.7.6" \
        "onnxruntime==1.32.0" \
        "paddleocr[doc-parser]==3.8.0"

# Trọng số nằm sẵn trong image (khoảng 2 GB), ghim phiên bản.
RUN /app/venv/bin/python - <<'PY'
from huggingface_hub import snapshot_download

MODELS = {
    "PaddleOCR-VL-1.8": "7ce6ff8e4aac449e61f6086641912161b09216ae",
    "PP-DocLayoutV4_onnx": "beb3488e0d7f3a3610d5dc9c2277de8fbdf40d1c",
}
for name, revision in MODELS.items():
    snapshot_download(f"PaddlePaddle/{name}", revision=revision, local_dir=f"/app/models/{name}")
PY
ENV HF_HUB_OFFLINE=1

WORKDIR /app
COPY cleanup.py handler.py smoke_test.py /app/

# Image nền đặt sẵn ENTRYPOINT là "vllm serve".
ENTRYPOINT []
CMD ["/app/venv/bin/python", "-u", "/app/handler.py"]
