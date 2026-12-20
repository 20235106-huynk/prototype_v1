# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-tts-worker:v1.0.0 .
FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 \
    python3-pip \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN pip3 install --no-cache-dir \
    "runpod~=1.7.6" \
    "numpy<2" \
    "torch>=2.4.0" \
    "torchaudio>=2.4.0"

COPY handler.py /app/handler.py

CMD ["python3", "-u", "/app/handler.py"]
