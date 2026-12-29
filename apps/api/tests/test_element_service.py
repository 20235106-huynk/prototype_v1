"""Tìm hình trong kho trước, chỉ vẽ mới khi được yêu cầu (PR-LIB-03)."""

import io
import re
import unicodedata
import uuid

import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import embeddings
from app.core.config import settings
from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.elements.models import ElementKind, ElementStatus, VisualElement
from app.domains.elements.service import (
    concept_key_of,
    create_visual_element,
    find_matching_element,
)
from app.media import ImageGenService

CONCEPT = "Cấu tạo ti thể"
PACK = "natural_sciences"


@pytest.fixture(autouse=True)
def drawn(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """Các lần gọi model vẽ hình."""
    calls: list[dict] = []
    original = ImageGenService.generate_image

    async def generate(self: ImageGenService, **options) -> bytes:
        calls.append(options)
        return await original(self, **options)

    monkeypatch.setattr(ImageGenService, "generate_image", generate)
    return calls


def _vector(x: float, y: float) -> list[float]:
    return [x, y] + [0.0] * (settings.EMBEDDING_DIM - 2)


def _embed_as(monkeypatch: pytest.MonkeyPatch, vector: list[float] | None) -> list[str]:
    texts: list[str] = []

    async def embed_text(text: str) -> list[float] | None:
        texts.append(text)
        return vector

    monkeypatch.setattr(embeddings, "embed_text", embed_text)
    return texts


async def _add(db: AsyncSession, concept: str = CONCEPT, **fields: object) -> VisualElement:
    element = VisualElement(
        **{
            "subject_pack": PACK,
            "kind": ElementKind.SCENE,
            "concept_key": concept_key_of(concept),
            "title": concept,
            "prompt_used": "a mitochondrion",
            "storage_key": f"elements/{PACK}/{uuid.uuid4()}.png",
            "width": 1024,
            "height": 768,
            "usage_count": 1,
        }
        | fields
    )
    db.add(element)
    await db.commit()
    return element


async def _find(db: AsyncSession, concept: str = CONCEPT, **options) -> VisualElement | None:
    return await find_matching_element(
        db, **{"concept_text": concept, "subject_pack": PACK} | options
    )


def test_concept_key_ignores_case_spaces_and_punctuation():
    assert concept_key_of("  Cấu tạo   TI THỂ. ") == "cấu tạo ti thể"
    assert concept_key_of(unicodedata.normalize("NFD", CONCEPT)) == "cấu tạo ti thể"
    assert concept_key_of("Lăng kính (tán sắc), \"cầu vồng\"") == "lăng kính tán sắc cầu vồng"
    assert len(concept_key_of("ý " * 300)) <= 160


async def test_same_concept_is_reused_without_drawing(db_session, drawn):
    element = await _add(db_session)

    found = await _find(db_session, "cấu tạo  Ti thể!")
    await db_session.commit()

    assert found.id == element.id
    await db_session.refresh(element)
    assert element.usage_count == 2
    assert await _find(db_session, "Quang hợp") is None
    assert drawn == []


@pytest.mark.parametrize(
    "fields", [{"status": ElementStatus.HIDDEN}, {"is_public": False}, {"subject_pack": "languages"}]
)
async def test_hidden_private_or_other_subject_is_never_reused(db_session, monkeypatch, fields):
    element = await _add(db_session, embedding=_vector(1, 0), **fields)
    assert await _find(db_session) is None
    # Cả khi tìm bằng vector.
    _embed_as(monkeypatch, _vector(1, 0))
    assert await _find(db_session, "Ty thể") is None
    await db_session.refresh(element)
    assert element.usage_count == 1


async def test_reviewed_image_of_the_same_subject_comes_first(db_session):
    shared = await _add(db_session, subject_pack="shared")
    assert (await _find(db_session)).id == shared.id
    own = await _add(db_session)
    assert (await _find(db_session)).id == own.id
    verified = await _add(db_session, status=ElementStatus.VERIFIED)
    assert (await _find(db_session)).id == verified.id


async def test_kind_limits_the_search(db_session):
    sticker = await _add(db_session, kind=ElementKind.STICKER)
    assert await _find(db_session, kind=ElementKind.SCENE) is None
    assert (await _find(db_session, kind=ElementKind.STICKER)).id == sticker.id


async def test_blank_concept_matches_nothing(db_session):
    await _add(db_session, "...")
    assert await _find(db_session, " ?! ") is None


async def test_similar_meaning_is_reused_only_above_the_threshold(db_session, monkeypatch, drawn):
    assert settings.ELEMENT_REUSE_SIMILARITY_THRESHOLD == 0.86
    near = await _add(db_session, "Ti thể", embedding=_vector(0.87, (1 - 0.87**2) ** 0.5))
    texts = _embed_as(monkeypatch, _vector(1, 0))

    assert (await _find(db_session, "Mitochondria")).id == near.id
    assert texts == ["Mitochondria"]
    near.embedding = _vector(0.85, (1 - 0.85**2) ** 0.5)
    await db_session.commit()
    assert await _find(db_session, "Mitochondria") is None
    assert drawn == []


async def test_vector_search_also_prefers_reviewed_images(db_session, monkeypatch):
    await _add(db_session, "Gần nhất", embedding=_vector(1, 0))
    verified = await _add(
        db_session,
        "Đã duyệt",
        embedding=_vector(0.95, (1 - 0.95**2) ** 0.5),
        status=ElementStatus.VERIFIED,
    )
    _embed_as(monkeypatch, _vector(1, 0))
    assert (await _find(db_session, "Mitochondria")).id == verified.id


async def test_embedding_service_down_means_no_match(db_session, monkeypatch):
    await _add(db_session, "Ti thể", embedding=_vector(1, 0))
    _embed_as(monkeypatch, None)
    assert await _find(db_session, "Mitochondria") is None


async def test_embedding_is_off_by_default():
    assert await embeddings.embed_text(CONCEPT) is None


@pytest.mark.parametrize("kind", list(ElementKind))
async def test_new_image_is_saved_for_the_library(
    db_session, monkeypatch, normal_user: User, drawn, kind
):
    texts = _embed_as(monkeypatch, _vector(1, 0))
    element = await create_visual_element(
        concept_text=CONCEPT,
        prompt="a mitochondrion cut open",
        subject_pack=PACK,
        style_prompt="clean scientific vector illustration",
        kind=kind,
        created_by_id=normal_user.id,
    )

    transparent = kind in (ElementKind.STICKER, ElementKind.CHARACTER)
    [call] = drawn
    assert call.get("transparent_bg", False) is transparent
    for part in (
        "a mitochondrion cut open",
        "clean scientific vector illustration",
        "no text",
        "no labels",
        "no watermark",
    ):
        assert part in call["prompt"]
    assert element.prompt_used == call["prompt"]

    assert re.fullmatch(rf"elements/{PACK}/[0-9a-f-]{{36}}\.png", element.storage_key)
    with Image.open(io.BytesIO(await get_private_storage().download_bytes(element.storage_key))) as im:
        assert (im.format, im.size) == ("PNG", (element.width, element.height))
        assert im.has_transparency_data is transparent
    assert (element.has_alpha, element.kind, element.usage_count) == (transparent, kind, 1)
    assert (element.title, element.concept_key) == (CONCEPT, "cấu tạo ti thể")
    assert texts == [CONCEPT]

    # Hàm này chưa ghi database: bên gọi thêm vào giao dịch của mình.
    db_session.add(element)
    await db_session.commit()
    assert element.created_by_id == normal_user.id
    assert (await _find(db_session)).id == element.id


async def test_jpeg_from_the_image_service_becomes_png(monkeypatch):
    async def generate(self: ImageGenService, **_options) -> bytes:
        buffer = io.BytesIO()
        Image.new("RGB", (64, 48), "red").save(buffer, "JPEG")
        return buffer.getvalue()

    monkeypatch.setattr(ImageGenService, "generate_image", generate)
    element = await create_visual_element(
        concept_text="ý " * 300,
        prompt="red",
        subject_pack="shared",
        style_prompt="",
        kind=ElementKind.SCENE,
        created_by_id=None,
    )
    data = await get_private_storage().download_bytes(element.storage_key)
    assert data.startswith(b"\x89PNG")
    assert (element.width, element.height, element.has_alpha) == (64, 48, False)
    assert len(element.title) <= 200 and len(element.concept_key) <= 160
    assert ", ," not in element.prompt_used
