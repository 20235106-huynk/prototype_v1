# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-tts-worker:v1.0.0 .
FROM runpod/pytorch:3.1.1-cu1281-torch280-ubuntu2404

# Base image đặt HF_HOME ở /workspace; đổi sang nơi Runpod để Cached Models.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/runpod-volume/huggingface-cache

RUN apt-get update && apt-get install -y --no-install-recommends \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# torch, torchaudio và ffmpeg đã có sẵn trong base image.
# TODO(PR-AI-03): Cài thư viện vieneu để chạy VieNeu-TTS-v3-Turbo.
RUN pip3 install --no-cache-dir \
    "runpod~=1.7.6" \
    "numpy<2"

COPY handler.py /app/handler.py

CMD ["python3", "-u", "/app/handler.py"]
