# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-flux-worker:v1.0.0 .
FROM runpod/pytorch:3.1.1-cu1281-torch280-ubuntu2404

# Base image đặt HF_HOME ở /workspace; đổi sang nơi Runpod để Cached Models.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/runpod-volume/huggingface-cache

WORKDIR /app

# torch đã có sẵn trong base image, không cài lại.
# TODO(PR-LIB-01): Cài thêm bộ tách nền (rembg hoặc BiRefNet-lite).
RUN pip3 install --no-cache-dir \
    "runpod~=1.7.6" \
    "diffusers>=0.31.0" \
    "transformers>=4.46.0" \
    "accelerate>=1.0.0" \
    "sentencepiece" \
    "protobuf" \
    "pillow"

COPY handler.py /app/handler.py

CMD ["python3", "-u", "/app/handler.py"]
