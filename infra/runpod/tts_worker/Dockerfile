# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-tts-worker:v1.0.0 .
# TODO(PR-AI-01): Đổi sang runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04 để bật nhanh.
FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04

# TODO(PR-AI-01): Đặt HF_HOME để dùng được /runpod-volume/huggingface-cache.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 \
    python3-pip \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# TODO(PR-AI-01): Bỏ cài torch, base image mới đã có sẵn.
# TODO(PR-AI-03): Cài thư viện của model TTS tiếng Việt đã chọn (VieNeu-TTS hoặc F5-TTS).
RUN pip3 install --no-cache-dir \
    "runpod~=1.7.6" \
    "numpy<2" \
    "torch>=2.4.0" \
    "torchaudio>=2.4.0"

COPY handler.py /app/handler.py

CMD ["python3", "-u", "/app/handler.py"]
