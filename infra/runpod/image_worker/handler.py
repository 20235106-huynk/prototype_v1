import base64
import io
import os
from typing import Any

import runpod
import torch
from diffusers import FluxPipeline

MODEL_ID = os.getenv("IMAGE_MODEL_ID", "black-forest-labs/FLUX.1-schnell")

# Load once at worker startup (module level) so subsequent jobs reuse GPU VRAM
pipe = FluxPipeline.from_pretrained(MODEL_ID, torch_dtype=torch.bfloat16)
pipe.to("cuda")


def handler(job: dict[str, Any]) -> dict[str, Any]:
    inp = job.get("input", {})
    prompt = str(inp.get("prompt", "")).strip()
    if not prompt:
        return {"error": "Missing 'prompt' in input."}

    width = int(inp.get("width", 1024))
    height = int(inp.get("height", 768))
    steps = int(inp.get("num_inference_steps", 4))

    image = pipe(
        prompt=prompt,
        width=width,
        height=height,
        num_inference_steps=steps,
        guidance_scale=0.0,
    ).images[0]

    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return {
        "image_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
        "format": "png",
    }


if __name__ == "__main__":
    runpod.serverless.start({"handler": handler})
