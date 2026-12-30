import base64
import io
import textwrap
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFont

from app.core.config import settings


class ImageGenService:
    async def generate_image(
        self,
        *,
        prompt: str,
        size: str = "1024x768",
        transparent_bg: bool = False,
    ) -> bytes:
        """Trả bytes ảnh. transparent_bg=True mà ảnh nhận về không tách được nền thì ValueError."""
        if settings.IMAGE_GEN_MOCK_MODE:
            if transparent_bg:
                return self._draw_sticker_placeholder()
            return self._draw_placeholder(prompt=prompt)

        data = await self._request_image(
            {"model": settings.IMAGE_GEN_MODEL, "prompt": prompt, "size": size}
        )
        if transparent_bg:
            data = await self._remove_background(data)
            self._check_transparency(data)
        return data

    async def _remove_background(self, data: bytes) -> bytes:
        with Image.open(io.BytesIO(data)) as image:
            mime_type = Image.MIME[image.format or "PNG"]
        url = f"data:{mime_type};base64,{base64.b64encode(data).decode('ascii')}"
        return await self._request_image(
            {
                "model": settings.IMAGE_CUTOUT_MODEL,
                "prompt": "Remove the background",
                "input_references": [{"type": "image_url", "image_url": {"url": url}}],
            }
        )

    async def _request_image(self, payload: dict[str, Any]) -> bytes:
        headers = {}
        if settings.effective_image_api_key:
            headers["Authorization"] = f"Bearer {settings.effective_image_api_key}"

        url = f"{settings.IMAGE_GEN_BASE_URL.rstrip('/')}/images/generations"
        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(
                url, json={**payload, "n": 1, "response_format": "b64_json"}, headers=headers
            )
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
    def _check_transparency(data: bytes) -> None:
        # Model tách nền có thể trả ảnh còn nguyên nền.
        with Image.open(io.BytesIO(data)) as image:
            if not image.has_transparency_data:
                raise ValueError(
                    "Image has no alpha channel: the cutout model did not remove the background."
                )
            lowest, highest = image.convert("RGBA").getchannel("A").getextrema()
        # Lấy mốc nửa trong suốt (128) và không xét diện tích, nên sticker nhỏ vẫn hợp lệ.
        if highest < 128:
            raise ValueError("Image is fully transparent: there is nothing to show.")
        if lowest >= 128:
            raise ValueError("Image is fully opaque: the background was not removed.")

    @staticmethod
    def _draw_placeholder(prompt: str, width: int = 800, height: int = 600) -> bytes:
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

    @staticmethod
    def _draw_sticker_placeholder(width: int = 800, height: int = 600) -> bytes:
        """Hình mẫu không chữ trên nền trong suốt, để thử giao diện sáng và tối không cần GPU."""
        img = Image.new("RGBA", (width, height), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([(200, 100), (600, 500)], fill=(56, 189, 248), outline=(79, 70, 229), width=8)
        draw.polygon([(400, 170), (520, 390), (280, 390)], fill=(16, 185, 129))

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
