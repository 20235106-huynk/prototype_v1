"""Hình nền trong suốt: hình mẫu khi mock và cờ transparent_bg gửi sang Runpod."""

import base64
import io

import pytest
from PIL import Image

from app.core.config import settings
from app.core.runpod import RunpodQueueClient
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


def _fake_runpod(monkeypatch: pytest.MonkeyPatch, image: bytes) -> list[dict]:
    """Bật đường Runpod, trả về `image` và ghi lại payload đã gửi."""
    payloads: list[dict] = []

    async def run_and_wait(self, payload: dict, **kwargs) -> dict:
        payloads.append(payload)
        return {"image_base64": base64.b64encode(image).decode("ascii")}

    monkeypatch.setattr(settings, "IMAGE_GEN_MOCK_MODE", False)
    monkeypatch.setattr(settings, "IMAGE_GEN_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", run_and_wait)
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


@pytest.mark.parametrize("transparent_bg", [False, True])
async def test_runpod_gets_flag_only_when_asked(
    monkeypatch: pytest.MonkeyPatch, transparent_bg: bool
) -> None:
    payloads = _fake_runpod(monkeypatch, _sticker_png())

    await ImageGenService().generate_image(prompt="quả tim", transparent_bg=transparent_bg)

    assert payloads[0].get("transparent_bg", False) is transparent_bg
    assert ("transparent_bg" in payloads[0]) is transparent_bg


async def test_old_worker_returning_opaque_image_is_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_runpod(monkeypatch, _png("RGB"))
    service = ImageGenService()

    with pytest.raises(ValueError, match="no alpha channel"):
        await service.generate_image(prompt="quả tim", transparent_bg=True)
    # Không xin tách nền thì ảnh RGB vẫn hợp lệ như trước.
    assert await service.generate_image(prompt="quả tim") == _png("RGB")


async def test_small_sticker_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_runpod(monkeypatch, _sticker_png())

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
    _fake_runpod(monkeypatch, image)

    with pytest.raises(ValueError, match=error):
        await ImageGenService().generate_image(prompt="quả tim", transparent_bg=True)
