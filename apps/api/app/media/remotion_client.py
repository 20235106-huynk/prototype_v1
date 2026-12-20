from typing import Any

import httpx

from app.core.config import settings
from app.media.slide_spec import SlideDeckSpec


class RemotionClient:
    async def render_video(
        self,
        deck: SlideDeckSpec,
        render_options: dict[str, Any] | None = None,
    ) -> bytes:
        url = f"{settings.REMOTION_SERVICE_URL.rstrip('/')}/render-video"
        headers = {"Content-Type": "application/json"}
        if settings.REMOTION_API_TOKEN:
            headers["Authorization"] = f"Bearer {settings.REMOTION_API_TOKEN}"

        payload: dict[str, Any] = {"deck": deck.model_dump(mode="json")}
        if render_options:
            payload["options"] = render_options

        async with httpx.AsyncClient(timeout=600.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            return resp.content
