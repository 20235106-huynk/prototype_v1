import asyncio
from typing import Any

import httpx

from app.core.config import settings
from app.media.slide_spec import SlideDeckSpec

# Video dài dựng lâu; vẫn chừa thời gian ghép bằng FFmpeg trước hạn RUN_TIMEOUT_SEC của lần chạy.
RENDER_TIMEOUT_SEC = 1300.0
# Tổng thời gian chờ renderer trả lời lệnh hủy, vì giáo viên đang đợi nút Dừng.
CANCEL_TIMEOUT_SEC = 10.0


class RemotionClient:
    """Gọi renderer cho một video. `render_id` là ID lần chạy, để hủy đúng video đó."""

    def __init__(self, render_id: str) -> None:
        self._render_id = render_id
        self._base_url = settings.REMOTION_SERVICE_URL.rstrip("/")
        self._headers = {}
        if settings.REMOTION_API_TOKEN:
            self._headers["Authorization"] = f"Bearer {settings.REMOTION_API_TOKEN}"

    async def render_video(
        self,
        deck: SlideDeckSpec,
        render_options: dict[str, Any] | None = None,
    ) -> bytes:
        payload: dict[str, Any] = {
            "render_id": self._render_id,
            "deck": deck.model_dump(mode="json"),
        }
        if render_options:
            payload["options"] = render_options

        async with httpx.AsyncClient(timeout=RENDER_TIMEOUT_SEC) as client:
            resp = await client.post(
                f"{self._base_url}/render-video", json=payload, headers=self._headers
            )
            resp.raise_for_status()
            return resp.content

    async def cancel(self) -> bool:
        """Dừng dựng. Trả True nếu video còn chờ tới lượt, tức là chưa tốn gì ở renderer."""
        # timeout của httpx tính riêng từng chặng (kết nối, gửi, nhận), nên đặt hạn chung ở ngoài.
        async with (
            asyncio.timeout(CANCEL_TIMEOUT_SEC),
            httpx.AsyncClient(timeout=None) as client,
        ):
            resp = await client.delete(
                f"{self._base_url}/renders/{self._render_id}", headers=self._headers
            )
        if resp.status_code == httpx.codes.NOT_FOUND:
            return False  # renderer chưa nhận, hoặc đã dựng xong
        resp.raise_for_status()
        return bool(resp.json()["was_waiting"])
