"""Hình nền trong suốt: hình mẫu khi mock và bước tách nền qua API."""

import base64
import io

import httpx
import pytest
from PIL import Image

from app.core.config import settings
from app.domains.lectures.slide_images import normalize_image
from app.media import ImageGenService


def _open(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


def _png(mode: str) -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, (8, 8)).save(buffer, format="PNG")
    return buffer.getvalue()


def _sticker_png(alpha: int = 255, background_alpha: int = 0) -> bytes:
    """Chấm vuông 16x16 trên ảnh 1024x1024, tức sticker rất nhỏ."""
    image = Image.new("RGBA", (1024, 1024), (0, 0, 0, background_alpha))
    image.paste((255, 0, 0, alpha), (500, 500, 516, 516))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _fake_api(
    monkeypatch: pytest.MonkeyPatch, cutout: bytes, drawn: bytes | None = None
) -> list[dict]:
    """Giả API hình: model vẽ trả `drawn`, model tách nền trả `cutout`. Ghi lại payload đã gửi."""
    payloads: list[dict] = []

    async def post(self, url: str, *, json: dict, headers: dict) -> httpx.Response:
        payloads.append(json)
        image = cutout if json["model"] == settings.IMAGE_CUTOUT_MODEL else drawn or _png("RGB")
        body = {"data": [{"b64_json": base64.b64encode(image).decode("ascii")}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(settings, "IMAGE_GEN_MOCK_MODE", False)
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return payloads


async def test_mock_sticker_has_transparent_corners() -> None:
    data = await ImageGenService().generate_image(prompt="quả tim", transparent_bg=True)

    image = _open(data)
    assert image.mode == "RGBA"
    for corner in [(0, 0), (image.width - 1, 0), (0, image.height - 1)]:
        assert image.getpixel(corner)[3] == 0
    assert image.getpixel((image.width // 2, image.height // 2))[3] == 255

    # Bước chuẩn hóa trước khi lưu lên slide không được làm mất nền trong suốt.
    saved, _ = normalize_image(data, as_png=True)
    assert _open(saved).getpixel((0, 0))[3] == 0


async def test_mock_image_keeps_background_by_default() -> None:
    data = await ImageGenService().generate_image(prompt="quả tim")

    assert _open(data).mode == "RGB"


async def test_background_is_removed_only_when_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    payloads = _fake_api(monkeypatch, _sticker_png())

    assert await ImageGenService().generate_image(prompt="quả tim") == _png("RGB")
    assert [payload["model"] for payload in payloads] == [settings.IMAGE_GEN_MODEL]

    payloads.clear()
    await ImageGenService().generate_image(prompt="quả tim", transparent_bg=True)
    draw, cutout = payloads
    assert (draw["model"], cutout["model"]) == (
        settings.IMAGE_GEN_MODEL,
        settings.IMAGE_CUTOUT_MODEL,
    )
    # API tách nền báo lỗi 400 nếu có prompt.
    assert "prompt" not in cutout
    drawn = base64.b64encode(_png("RGB")).decode("ascii")
    assert cutout["input_references"][0]["image_url"]["url"] == f"data:image/png;base64,{drawn}"


async def test_cutout_that_keeps_the_background_is_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_api(monkeypatch, _png("RGB"))

    with pytest.raises(ValueError, match="no alpha channel"):
        await ImageGenService().generate_image(prompt="quả tim", transparent_bg=True)


async def test_small_sticker_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_api(monkeypatch, _sticker_png())

    data = await ImageGenService().generate_image(prompt="quả tim", transparent_bg=True)

    assert data == _sticker_png()


@pytest.mark.parametrize(
    ("image", "error"),
    [
        # Alpha gần 0 ở mọi điểm: giáo viên sẽ nhận một hình trống.
        (_sticker_png(alpha=3, background_alpha=1), "fully transparent"),
        # Alpha gần 255 ở mọi điểm: chưa tách được gì.
        (_sticker_png(alpha=255, background_alpha=250), "fully opaque"),
    ],
)
async def test_useless_cutout_is_an_error(
    monkeypatch: pytest.MonkeyPatch, image: bytes, error: str
) -> None:
    _fake_api(monkeypatch, image)

    with pytest.raises(ValueError, match=error):
        await ImageGenService().generate_image(prompt="quả tim", transparent_bg=True)
