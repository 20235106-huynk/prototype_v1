import base64
import io
import math
import os
from typing import Any

import runpod
import torch
from background import remove_background
from diffusers import Flux2KleinPipeline

MODEL_ID = os.getenv("IMAGE_MODEL_ID", "black-forest-labs/FLUX.2-klein-4B")

# Nạp một lần khi khởi động worker để các job sau dùng lại VRAM đã nạp.
pipe = Flux2KleinPipeline.from_pretrained(MODEL_ID, torch_dtype=torch.bfloat16)
pipe.to("cuda")


def safe_size(value: Any, default: int) -> int:
    """Đổi kích thước sang số nguyên hợp lệ (256..1280, bội số của 16)."""
    if value is None or isinstance(value, bool):
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(num):
        return default
    clamped = max(256, min(1280, int(num)))
    return (clamped // 16) * 16


def handler(job: dict[str, Any]) -> dict[str, Any]:
    inp = job.get("input", {})
    prompt = str(inp.get("prompt", "")).strip()
    if not prompt:
        return {"error": "Missing 'prompt' in input."}

    width = safe_size(inp.get("width"), 1024)
    height = safe_size(inp.get("height"), 768)
    raw_steps = inp.get("num_inference_steps")
    steps = 4 if raw_steps is None else int(raw_steps)

    oom = False
    try:
        with torch.inference_mode():
            image = pipe(
                prompt=prompt,
                width=width,
                height=height,
                num_inference_steps=steps,
                guidance_scale=1.0,
            ).images[0]

            # Tách nền lỗi thì để job thất bại, không trả ảnh còn nền.
            if inp.get("transparent_bg") is True:
                image = remove_background(image)
    except torch.cuda.OutOfMemoryError:
        oom = True

    if oom:
        # Giải phóng VRAM sau khi ra khỏi khối except để traceback không giữ tensor.
        torch.cuda.empty_cache()
        return {"error": f"GPU out of memory at {width}x{height}."}

    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return {
        "image_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
        "format": "png",
    }


if __name__ == "__main__":
    runpod.serverless.start({"handler": handler})
