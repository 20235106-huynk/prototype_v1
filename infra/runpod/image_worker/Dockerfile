# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-flux-worker:v1.0.0 .
FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 \
    python3-pip \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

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
