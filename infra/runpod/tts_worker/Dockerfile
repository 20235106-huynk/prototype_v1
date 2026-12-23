# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-tts-worker:v1.0.0 .
FROM runpod/pytorch:3.1.1-cu1281-torch280-ubuntu2404

# Trọng số nằm sẵn trong image (khoảng 360 MB), không dùng Cached Models: model này cần
# hai repo mà mỗi endpoint chỉ gắn được một.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/huggingface

RUN apt-get update && apt-get install -y --no-install-recommends \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# torch, torchaudio và ffmpeg đã có sẵn trong base image.
RUN pip3 install --no-cache-dir \
    "runpod~=1.7.6" \
    "transformers==4.57.6" \
    "vieneu==3.9.0"

# Ghim phiên bản trọng số. SDK chỉ biết tìm nhánh main nên phải trỏ refs/main vào đó.
RUN python3 - <<'PY'
from pathlib import Path

from huggingface_hub import snapshot_download

MODELS = {
    "pnnbao-ump/VieNeu-TTS-v3-Turbo": "b5daee790bf7f94da74232259b4d8388dd2b80a7",
    "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano": "6aa02b01e445cc585582cf0ba480bc3ea6c8dd68",
}
# Chỉ lấy file mà bản PyTorch dùng, bỏ bản GGUF và ONNX dành cho CPU.
FILES = {
    "pnnbao-ump/VieNeu-TTS-v3-Turbo": ["update/*", "config.json", "speaker_encoder.onnx", "LICENSE", "NOTICE"],
}
for repo, revision in MODELS.items():
    path = Path(snapshot_download(repo, revision=revision, allow_patterns=FILES.get(repo)))
    refs = path.parent.parent / "refs"
    refs.mkdir(exist_ok=True)
    (refs / "main").write_text(revision)
PY
ENV HF_HUB_OFFLINE=1

COPY handler.py /app/handler.py

CMD ["python3", "-u", "/app/handler.py"]
