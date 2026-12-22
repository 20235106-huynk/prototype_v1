import base64
import io
import textwrap

import httpx
from PIL import Image, ImageDraw, ImageFont

from app.core.config import settings
from app.core.runpod import RunpodQueueClient


class ImageGenService:
    # TODO(PR-LIB-01): Thêm tham số transparent_bg (mặc định False) để xin hình nền trong suốt.
    async def generate_image(
        self,
        *,
        prompt: str,
        size: str = "1024x768",
    ) -> bytes:
        if settings.IMAGE_GEN_MOCK_MODE:
            return self._draw_placeholder(prompt=prompt)

        if settings.IMAGE_GEN_PROVIDER == "runpod_queue":
            return await self._via_runpod_queue(prompt=prompt, size=size)

        return await self._via_openai_http(prompt=prompt, size=size)

    async def _via_runpod_queue(self, *, prompt: str, size: str) -> bytes:
        width, height = self._parse_size(size)
        client = RunpodQueueClient(
            endpoint_base_url=settings.IMAGE_GEN_BASE_URL,
            api_key=settings.effective_image_api_key,
        )
        # TODO(PR-LIB-01): Gửi cờ transparent_bg sang Runpod worker.
        output = await client.run_and_wait(
            {
                "prompt": prompt,
                "width": width,
                "height": height,
                "model": settings.IMAGE_GEN_MODEL,
                "num_inference_steps": 4,
            }
        )
        if output.get("image_base64"):
            return base64.b64decode(output["image_base64"])
        if output.get("image_url"):
            async with httpx.AsyncClient(timeout=60.0) as http:
                resp = await http.get(output["image_url"])
                resp.raise_for_status()
                return resp.content
        raise ValueError(f"Unexpected Runpod image payload keys: {list(output.keys())}")

    async def _via_openai_http(self, *, prompt: str, size: str) -> bytes:
        headers = {"Content-Type": "application/json"}
        if settings.effective_image_api_key:
            headers["Authorization"] = f"Bearer {settings.effective_image_api_key}"

        url = f"{settings.IMAGE_GEN_BASE_URL.rstrip('/')}/images/generations"
        payload = {
            "model": settings.IMAGE_GEN_MODEL,
            "prompt": prompt,
            "n": 1,
            "size": size,
            "response_format": "b64_json",
        }
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            item = resp.json()["data"][0]
            if item.get("b64_json"):
                return base64.b64decode(item["b64_json"])
            if item.get("url"):
                img_resp = await client.get(item["url"])
                img_resp.raise_for_status()
                return img_resp.content
            raise ValueError("Image response contained neither b64_json nor url.")

    @staticmethod
    def _parse_size(size: str) -> tuple[int, int]:
        try:
            w, h = size.lower().split("x", maxsplit=1)
            return int(w), int(h)
        except Exception:
            return 1024, 768

    @staticmethod
    def _draw_placeholder(prompt: str, width: int = 800, height: int = 600) -> bytes:
        # TODO(PR-LIB-01): Khi transparent_bg=True, vẽ hình mẫu trên nền RGBA trong suốt
        # (0, 0, 0, 0).
        img = Image.new("RGB", (width, height), color=(24, 37, 64))
        draw = ImageDraw.Draw(img)

        for x in range(40, width, 60):
            draw.line([(x, 0), (x, height)], fill=(34, 52, 86), width=1)
        for y in range(40, height, 60):
            draw.line([(0, y), (width, y)], fill=(34, 52, 86), width=1)

        draw.rounded_rectangle(
            [(48, 48), (width - 48, height - 48)],
            radius=24,
            fill=(15, 23, 42),
            outline=(56, 189, 248),
            width=3,
        )
        draw.ellipse([(140, 140), (280, 280)], fill=(56, 189, 248), outline=(129, 140, 248), width=4)
        draw.ellipse([(330, 120), (470, 260)], fill=(129, 140, 248), outline=(56, 189, 248), width=4)
        draw.ellipse([(520, 150), (650, 280)], fill=(16, 185, 129), outline=(56, 189, 248), width=4)
        draw.line([(280, 210), (330, 195)], fill=(226, 232, 240), width=4)
        draw.line([(470, 195), (520, 215)], fill=(226, 232, 240), width=4)

        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
            small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16)
        except OSError:
            font = ImageFont.load_default()
            small_font = font

        draw.text((80, 325), "Minh họa mẫu (Mock Mode)", fill=(56, 189, 248), font=font)
        y_cursor = 365
        for line in textwrap.wrap(prompt, width=54)[:4]:
            draw.text((80, y_cursor), line, fill=(203, 213, 225), font=small_font)
            y_cursor += 28

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
