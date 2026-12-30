# Build từ thư mục infra/vast: docker build infra/vast
# Một image cho cả hai model, chạy chung một GPU. Mỗi model một môi trường Python riêng vì cần
# phiên bản thư viện khác nhau.
# Bản CUDA 12.9: bản mới hơn của vLLM đòi driver mà nhiều máy chưa có.
FROM vllm/vllm-openai:v0.32.0-x86_64-cu129

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    libsndfile1 \
    openssl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.17 /uv /usr/local/bin/uv

# torchcodec trong image nền build cho CUDA 13 nên vLLM tắt ngay khi khởi động
# (https://github.com/vllm-project/vllm/issues/63121). Nó chỉ dùng cho âm thanh và video.
RUN uv pip uninstall --system --break-system-packages torchcodec

# Giọng đọc.
RUN uv venv --python 3.12 /app/venv-tts \
    && uv pip install --no-cache --python /app/venv-tts/bin/python \
        "torch==2.8.0" \
        "torchaudio==2.8.0" \
        "transformers==4.57.6" \
        "vieneu==3.9.0"

# Đọc chữ: PaddleOCR dò bố cục trang bằng ONNX trên CPU, phần đọc chữ do vLLM chạy trên GPU, nên
# không cần cài PaddlePaddle.
RUN uv venv --python 3.12 /app/venv-ocr \
    && uv pip install --no-cache --python /app/venv-ocr/bin/python \
        "onnxruntime==1.32.0" \
        "paddleocr[doc-parser]==3.8.0"

# Trọng số nằm sẵn trong image, ghim phiên bản. VieNeu chỉ biết tìm nhánh main trong bộ nhớ đệm của
# Hugging Face nên phải trỏ refs/main vào phiên bản đã ghim.
ENV HF_HOME=/app/huggingface
RUN /app/venv-tts/bin/python - <<'PY'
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
RUN /app/venv-ocr/bin/python - <<'PY'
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
COPY common/ /app/common/
COPY tts_worker/ /app/tts_worker/
COPY ocr_worker/ /app/ocr_worker/
ENV PYTHONPATH=/app/common

# Image nền đặt sẵn ENTRYPOINT là "vllm serve".
ENTRYPOINT []
CMD ["bash", "/app/common/start.sh"]
