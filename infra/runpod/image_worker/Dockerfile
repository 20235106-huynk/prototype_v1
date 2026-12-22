# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-flux-worker:v1.0.0 .
# TODO(PR-AI-01): Đổi sang runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04 để bật nhanh.
FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04

# TODO(PR-AI-01): Đặt HF_HOME để dùng được /runpod-volume/huggingface-cache.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 \
    python3-pip \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# TODO(PR-AI-01): Bỏ cài torch, base image mới đã có sẵn.
# TODO(PR-LIB-01): Cài thêm bộ tách nền (rembg hoặc BiRefNet-lite).
RUN pip3 install --no-cache-dir \
    "runpod~=1.7.6" \
    "torch>=2.4.0" \
    "diffusers>=0.31.0" \
    "transformers>=4.46.0" \
    "accelerate>=1.0.0" \
    "sentencepiece" \
    "protobuf" \
    "pillow"

COPY handler.py /app/handler.py

CMD ["python3", "-u", "/app/handler.py"]
