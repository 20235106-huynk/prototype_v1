"""Tách nền ảnh bằng BiRefNet-lite (mã và trọng số giấy phép MIT)."""

import torch
from PIL import Image
from torchvision.transforms import functional as F
from transformers import AutoModelForImageSegmentation

# Dockerfile tải sẵn mã và trọng số vào đây, lúc chạy không cần mạng.
MODEL_DIR = "/app/birefnet"
INPUT_SIZE = [1024, 1024]

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
# CPU chỉ dùng để chạy thử lúc build image, và CPU cần float32.
DTYPE = torch.float16 if DEVICE == "cuda" else torch.float32

# Nạp ở cấp module để model nằm sẵn trong VRAM giữa các job.
model = AutoModelForImageSegmentation.from_pretrained(
    MODEL_DIR, trust_remote_code=True, local_files_only=True
)
model.to(device=DEVICE, dtype=DTYPE).eval()


def remove_background(image: Image.Image) -> Image.Image:
    """Trả bản RGBA của ảnh, phần nền có alpha bằng 0."""
    rgb = image.convert("RGB")
    pixels = F.to_tensor(F.resize(rgb, INPUT_SIZE))
    pixels = F.normalize(pixels, [0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    with torch.inference_mode():
        mask = model(pixels.unsqueeze(0).to(DEVICE, DTYPE))[-1].sigmoid()
    result = rgb.copy()
    result.putalpha(F.to_pil_image(mask[0].float().cpu()).resize(rgb.size))
    return result
