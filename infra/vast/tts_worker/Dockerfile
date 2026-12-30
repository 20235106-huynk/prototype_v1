# Build từ thư mục infra/vast: docker build -f tts_worker/Dockerfile .
# Vast.ai tính tiền tải image và mỗi máy mới phải tải lại, nên chọn nền gọn (khoảng 4 GB khi nén).
FROM pytorch/pytorch:2.8.0-cuda12.8-cudnn9-runtime

# Trọng số nằm sẵn trong image (khoảng 360 MB), worker không phải tải gì khi khởi động.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/huggingface

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ffmpeg \
    libsndfile1 \
    openssl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# torch đã có sẵn trong image nền. setuptools: PyWorker còn dùng distutils.
RUN pip install --no-cache-dir \
    "torch==2.8.0" \
    "torchaudio==2.8.0" \
    "setuptools" \
    "transformers==4.57.6" \
    "vastai==1.15.1" \
    "vieneu==3.9.0"

# Ghim phiên bản trọng số. SDK chỉ biết tìm nhánh main nên phải trỏ refs/main vào đó.
RUN python - <<'PY'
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

COPY common/ tts_worker/handler.py /app/

CMD ["bash", "/app/start.sh"]
