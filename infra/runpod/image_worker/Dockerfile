# Build for Runpod x86_64 GPU hosts:
# docker build --platform=linux/amd64 -t <docker-user>/lecture-flux-worker:v1.0.0 .
FROM runpod/pytorch:3.1.1-cu1281-torch280-ubuntu2404

# Base image đặt HF_HOME ở /workspace; đổi sang nơi Runpod để Cached Models.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/runpod-volume/huggingface-cache

WORKDIR /app

# torch và torchvision đã có sẵn trong base image, không cài lại.
# timm, kornia, einops là thư viện mà mã BiRefNet-lite cần. Mã đó đã ghim nên transformers
# cũng ghim đúng bản đã chạy thử, tránh bản mới làm hỏng.
RUN pip3 install --no-cache-dir \
    "runpod~=1.7.6" \
    "diffusers>=0.31.0" \
    "transformers==5.27.1" \
    "accelerate>=1.0.0" \
    "sentencepiece" \
    "protobuf" \
    "pillow" \
    "timm==1.0.32" \
    "kornia==0.9.2" \
    "einops==0.8.2"

# Bộ tách nền đóng sẵn trong image (khoảng 180 MB, ghim phiên bản): ô Cached Models của
# endpoint đã dùng cho model vẽ hình. Không để trong HF_HOME vì volume sẽ che mất.
RUN HF_HOME=/tmp/hf python3 - <<'PY' && rm -rf /tmp/hf
from huggingface_hub import snapshot_download

snapshot_download(
    "ZhengPeng7/BiRefNet_lite",
    revision="2ae66b9b0d60c56f52edeb37328a1fa5e425bfcc",
    local_dir="/app/birefnet",
    allow_patterns=["config.json", "BiRefNet_config.py", "birefnet.py", "model.safetensors"],
)
PY
# transformers chép mã của model vào đây khi nạp.
ENV HF_MODULES_CACHE=/app/hf-modules

COPY handler.py background.py /app/

CMD ["python3", "-u", "/app/handler.py"]
