from openai import AsyncOpenAI

from app.core.config import settings

# Giới hạn độ dài chuỗi gửi sang dịch vụ nhúng vector.
MAX_EMBED_CHARS = 4000


async def embed_text(text: str) -> list[float] | None:
    """Tạo vector ngữ nghĩa cho đoạn văn bản; trả None khi tắt, lỗi hoặc sai số chiều."""
    if not settings.EMBEDDING_ENABLED or not settings.EMBEDDING_BASE_URL:
        return None
    cleaned = text.strip()
    if not cleaned:
        return None
    try:
        async with AsyncOpenAI(
            base_url=settings.EMBEDDING_BASE_URL,
            api_key=settings.EMBEDDING_API_KEY or settings.RUNPOD_API_KEY or "not-needed",
            timeout=60.0,
        ) as client:
            resp = await client.embeddings.create(
                model=settings.EMBEDDING_MODEL,
                input=cleaned[:MAX_EMBED_CHARS],
            )
        vec = resp.data[0].embedding
        return vec if len(vec) == settings.EMBEDDING_DIM else None
    except Exception:
        return None
