import asyncio
import io
import unicodedata
import uuid

from PIL import Image
from sqlalchemy import case, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import embeddings
from app.core.config import settings
from app.core.storage import get_private_storage
from app.domains.elements.models import ElementKind, ElementStatus, VisualElement
from app.media.image_gen import ImageGenService

MAX_CONCEPT_KEY_LEN = 160
MAX_TITLE_LEN = 200
PROMPT_SUFFIX = "isolated subject, no text, no labels, no watermark"
TRANSPARENT_KINDS = frozenset({ElementKind.STICKER, ElementKind.CHARACTER})


def concept_key_of(text: str) -> str:
    """Chuẩn hóa khái niệm để so khớp trùng tên trước khi gọi dịch vụ nhúng vector."""
    normalized = unicodedata.normalize("NFC", text).lower()
    without_punct = "".join(
        " " if unicodedata.category(ch).startswith("P") else ch for ch in normalized
    )
    return " ".join(without_punct.split())[:MAX_CONCEPT_KEY_LEN].strip()


async def find_matching_element(
    db: AsyncSession,
    *,
    concept_text: str,
    subject_pack: str,
    kind: ElementKind | None = None,
) -> VisualElement | None:
    """Tìm hình phù hợp trong kho và tăng usage_count (không commit, không gọi model vẽ)."""
    key = concept_key_of(concept_text)
    if not key:
        return None

    filters = [
        VisualElement.is_public.is_(True),
        VisualElement.status != ElementStatus.HIDDEN,
        VisualElement.subject_pack.in_((subject_pack, "shared")),
    ]
    if kind is not None:
        filters.append(VisualElement.kind == kind)

    verified_rank = case((VisualElement.status == ElementStatus.VERIFIED, 0), else_=1)
    pack_rank = case((VisualElement.subject_pack == subject_pack, 0), else_=1)

    # Khớp đúng concept_key trước để đỡ tốn một lần gọi embedding.
    exact_stmt = (
        select(VisualElement)
        .where(*filters, VisualElement.concept_key == key)
        .order_by(
            verified_rank,
            pack_rank,
            VisualElement.usage_count.desc(),
            VisualElement.created_at.desc(),
        )
        .limit(1)
    )
    match = (await db.scalars(exact_stmt)).first()

    if match is None:
        query_vec = await embeddings.embed_text(concept_text)
        if query_vec is not None:
            # MATERIALIZED để lọc theo môn và trạng thái trước rồi so vector chính xác,
            # tránh chỉ mục HNSW lấy nhầm hình ngoài môn làm sót kết quả đúng.
            candidates = (
                select(VisualElement.id, VisualElement.embedding)
                .where(*filters, VisualElement.embedding.is_not(None))
                .cte("candidate_elements")
                .prefix_with("MATERIALIZED")
            )
            distance = candidates.c.embedding.cosine_distance(query_vec)
            max_distance = 1.0 - settings.ELEMENT_REUSE_SIMILARITY_THRESHOLD
            vec_stmt = (
                select(VisualElement)
                .join(candidates, candidates.c.id == VisualElement.id)
                .where(distance <= max_distance)
                .order_by(verified_rank, pack_rank, distance)
                .limit(1)
            )
            match = (await db.scalars(vec_stmt)).first()

    if match is None:
        return None

    # Tăng ngay trong SQL để hai lần chạy cùng lúc không làm mất lượt dùng.
    await db.execute(
        update(VisualElement)
        .where(VisualElement.id == match.id)
        .values(usage_count=VisualElement.usage_count + 1)
    )
    return match


def _ensure_png(data: bytes) -> tuple[bytes, int, int, bool]:
    """Đọc kích thước, kênh trong suốt và đổi sang PNG nếu dịch vụ ảnh trả định dạng khác."""
    with Image.open(io.BytesIO(data)) as image:
        image.load()  # file hỏng giữa chừng thì lỗi ngay, không lọt vào kho
        width, height = image.size
        has_alpha = image.has_transparency_data
        if image.format == "PNG":
            return data, width, height, has_alpha
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue(), width, height, has_alpha


def _build_prompt(prompt: str, style_prompt: str) -> str:
    parts = [
        part.strip().rstrip(",").strip()
        for part in (prompt, style_prompt, PROMPT_SUFFIX)
        if part and part.strip().rstrip(",").strip()
    ]
    return ", ".join(parts)


async def create_visual_element(
    *,
    concept_text: str,
    prompt: str,
    subject_pack: str,
    style_prompt: str = "",
    kind: ElementKind,
    created_by_id: uuid.UUID | None = None,
) -> VisualElement:
    """Vẽ hình mới, lưu PNG vào kho riêng tư và trả bản ghi chưa thêm vào session."""
    full_prompt = _build_prompt(prompt, style_prompt)
    transparent_bg = kind in TRANSPARENT_KINDS
    raw_bytes = await ImageGenService().generate_image(
        prompt=full_prompt,
        transparent_bg=transparent_bg,
    )
    png_bytes, width, height, has_alpha = await asyncio.to_thread(_ensure_png, raw_bytes)

    storage_key = f"elements/{subject_pack}/{uuid.uuid4()}.png"
    await get_private_storage().upload_bytes(storage_key, png_bytes, content_type="image/png")
    embedding = await embeddings.embed_text(concept_text)

    return VisualElement(
        subject_pack=subject_pack,
        kind=kind,
        concept_key=concept_key_of(concept_text),
        title=concept_text.strip()[:MAX_TITLE_LEN].strip(),
        prompt_used=full_prompt,
        storage_key=storage_key,
        width=width,
        height=height,
        has_alpha=has_alpha,
        embedding=embedding,
        usage_count=1,
        status=ElementStatus.AUTO,
        is_public=True,
        created_by_id=created_by_id,
    )
