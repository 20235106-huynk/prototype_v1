"""Slide dùng lại hình trong kho, hình AI mới vẽ được cất vào kho (PR-LIB-04)."""

import io
import uuid
from typing import Any

import pytest
from PIL import Image
from sqlalchemy import select

from app.core import embeddings
from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.elements.models import ElementKind, ElementStatus, VisualElement
from app.domains.elements.service import concept_key_of
from app.domains.lectures import slide_images
from app.domains.lectures.models import Lecture, LectureStatus
from app.domains.lectures.schemas import ImageRequestItem
from app.domains.lectures.source_images import LAYOUTS_WITHOUT_IMAGE
from app.media import ImageGenService
from app.media.slide_renderer import SlideRenderer
from app.media.slide_spec import SlideDeckSpec, SlideSpec, resolve_theme
from app.workers.runs import image as image_worker
from app.workers.runs.slide_rewrite import KEPT_FIELDS
from tests.sample_files import make_image
from tests.test_outline_flow import (  # noqa: F401 (events, sessions là fixture)
    Events,
    Sessions,
    _committed_lecture,
    _reload,
    events,
    sessions,
)
from tests.test_slides_run import OUTLINE, _run, worker  # noqa: F401

LECTURES = "/api/v1/lectures"


@pytest.fixture
def image_sessions(monkeypatch: pytest.MonkeyPatch, worker: Sessions) -> Sessions:  # noqa: F811
    monkeypatch.setattr(image_worker, "AsyncSessionLocal", worker)
    return worker


@pytest.fixture
def no_drawing(monkeypatch: pytest.MonkeyPatch) -> None:
    async def generate(*_args: Any, **_options: Any) -> bytes:
        raise AssertionError("Lần chạy slides không được vẽ hình AI")

    monkeypatch.setattr(ImageGenService, "generate_image", generate)


async def _add_element(sessions: Sessions, user: User, concept: str) -> VisualElement:  # noqa: F811
    key = f"elements/general/{uuid.uuid4()}.png"
    await get_private_storage().upload_bytes(key, make_image(), content_type="image/png")
    element = VisualElement(
        subject_pack="general",
        kind=ElementKind.SCENE,
        concept_key=concept_key_of(concept),
        title=concept,
        prompt_used="x",
        storage_key=key,
        width=320,
        height=240,
        usage_count=1,
        created_by_id=user.id,  # committed_user xóa hình theo người tạo khi hết test
    )
    async with sessions() as db:
        db.add(element)
        await db.commit()
    return element


async def _elements(sessions: Sessions, user: User) -> list[VisualElement]:  # noqa: F811
    async with sessions() as db:
        query = select(VisualElement).where(VisualElement.created_by_id == user.id)
        return list((await db.scalars(query)).all())


def _waiting(lecture: Lecture) -> list[SlideSpec]:
    """Slide AI muốn có hình mà chưa có."""
    slides = SlideDeckSpec.model_validate(lecture.deck_json).slides
    return [s for s in slides if (s.image_prompt or s.image_hint) and not s.image_key]


def _reports(job: Any) -> list[str]:
    return [step["detail"] for step in job.agent_trace if step.get("agent") == "ElementLibrary"]


# --- Lần chạy slides ---


async def test_slides_run_uses_library_images(
    worker: Sessions, committed_user: User, events: Events, no_drawing: None  # noqa: F811
):
    lecture = await _committed_lecture(
        worker, committed_user, outline_json=OUTLINE, include_images=True, subject_pack="general"
    )
    assert await _run(worker, lecture) == "completed"
    saved, job, _ = await _reload(worker, lecture)
    waiting = _waiting(saved)
    assert waiting and all(s.visual_element_id is None for s in waiting)
    assert _reports(job) == [f"Đã dùng 0 hình có sẵn, {len(waiting)} chỗ chờ thêm hình"]

    target = next(s for s in waiting if s.layout not in LAYOUTS_WITHOUT_IMAGE)
    element = await _add_element(worker, committed_user, target.image_hint)
    events.sent.clear()
    assert await _run(worker, lecture) == "completed"

    async with worker() as db:
        saved = await db.get_one(Lecture, lecture.id)
    slides = SlideDeckSpec.model_validate(saved.deck_json).slides
    reused = [s for s in slides if s.visual_element_id]
    assert reused
    for slide in reused:
        assert concept_key_of(slide.image_hint) == element.concept_key
        assert (slide.visual_element_id, slide.image_source) == (str(element.id), "ai")
        # Bản sao trong thư mục của bài, để dọn kho không làm bài mất hình.
        assert slide.image_key.startswith(f"lectures/{lecture.id}/visuals/")
        data = await get_private_storage().download_bytes(slide.image_key)
        assert data == await get_private_storage().download_bytes(element.storage_key)
    [element] = await _elements(worker, committed_user)
    assert element.usage_count == 1 + len(reused)
    report = f"Đã dùng {len(reused)} hình có sẵn, {len(_waiting(saved))} chỗ chờ thêm hình"
    assert report in [data.get("message") for name, data in events.sent if name == "progress"]


async def test_hidden_image_leaves_the_placeholder(
    worker: Sessions, committed_user: User, events: Events, no_drawing: None  # noqa: F811
):
    lecture = await _committed_lecture(
        worker, committed_user, outline_json=OUTLINE, include_images=True, subject_pack="general"
    )
    await _run(worker, lecture)
    waiting = _waiting((await _reload(worker, lecture))[0])
    element = await _add_element(worker, committed_user, waiting[0].image_hint)
    async with worker() as db:
        (await db.get_one(VisualElement, element.id)).status = ElementStatus.HIDDEN
        await db.commit()

    await _run(worker, lecture)
    async with worker() as db:
        saved = await db.get_one(Lecture, lecture.id)
    assert len(_waiting(saved)) == len(waiting)


@pytest.mark.parametrize("broken", ["search", "file"])
async def test_library_trouble_does_not_stop_the_run(
    worker: Sessions,  # noqa: F811
    committed_user: User,
    events: Events,  # noqa: F811
    no_drawing: None,
    monkeypatch: pytest.MonkeyPatch,
    broken: str,
):
    lecture = await _committed_lecture(
        worker, committed_user, outline_json=OUTLINE, include_images=True, subject_pack="general"
    )
    if broken == "search":

        async def embed_text(text: str) -> None:
            raise RuntimeError("embedding down")

        monkeypatch.setattr(embeddings, "embed_text", embed_text)
    else:
        await _run(worker, lecture)
        for slide in _waiting((await _reload(worker, lecture))[0]):
            element = await _add_element(worker, committed_user, slide.image_hint)
            await get_private_storage().delete_key(element.storage_key)

    assert await _run(worker, lecture) == "completed"
    async with worker() as db:
        saved = await db.get_one(Lecture, lecture.id)
    assert _waiting(saved)
    assert all(s.get("visual_element_id") is None for s in saved.deck_json["slides"])
    # Không gắn được thì không tính là một lượt dùng.
    assert all(e.usage_count == 1 for e in await _elements(worker, committed_user))


# --- Lần chạy image ---


def _slide(number: int, **fields: Any) -> dict:
    return {"slide_id": f"s{number}", "slide_number": number, "title": f"Slide {number}"} | fields


async def _draw(sessions: Sessions, user: User, slides: list[dict], *items: ImageRequestItem):  # noqa: F811
    lecture = await _committed_lecture(
        sessions,
        user,
        deck_json={"deck_title": "Quang hợp", "slides": slides},
        subject_pack="natural_sciences",
        status=LectureStatus.SLIDES_READY,
    )
    async with sessions() as db:
        job = await slide_images.request_images(db, await db.get_one(Lecture, lecture.id), list(items))
    assert await image_worker.run_image({}, str(job.id)) == "completed"
    async with sessions() as db:
        saved = await db.get_one(Lecture, lecture.id)
    return {s["slide_id"]: s for s in saved.deck_json["slides"]}


async def test_new_images_go_to_the_library(
    image_sessions: Sessions, committed_user: User, events: Events  # noqa: F811
):
    slides = await _draw(
        image_sessions,
        committed_user,
        [_slide(1, image_hint="Chiếc lá"), _slide(2), _slide(3, image_hint="Rễ"), _slide(4)],
        ImageRequestItem(slide_id="s1", image_prompt="lá cây của lớp cô Hoa", kind="sticker"),
        *(ImageRequestItem(slide_id=f"s{n}") for n in (2, 3, 4)),
    )

    elements = {e.title: e for e in await _elements(image_sessions, committed_user)}
    # Tên trong kho ai cũng thấy, nên không lấy từ lời nhắc giáo viên tự gõ.
    assert set(elements) == {"Chiếc lá", "Slide 2", "Rễ", "Slide 4"}
    leaf = elements["Chiếc lá"]
    assert (leaf.kind, leaf.has_alpha, leaf.subject_pack) == ("sticker", True, "natural_sciences")
    assert "lá cây của lớp cô Hoa" in leaf.prompt_used
    assert "scientific" in leaf.prompt_used  # phong cách của gói môn
    assert elements["Rễ"].kind == ElementKind.SCENE
    for slide_id, title in (("s1", "Chiếc lá"), ("s2", "Slide 2"), ("s3", "Rễ"), ("s4", "Slide 4")):
        slide, element = slides[slide_id], elements[title]
        assert (slide["visual_element_id"], element.usage_count) == (str(element.id), 1)
        assert slide["image_key"].startswith("lectures/")
        assert slide["image_source"] == "ai"
        data = await get_private_storage().download_bytes(slide["image_key"])
        assert data == await get_private_storage().download_bytes(element.storage_key)
    assert slides["s1"]["image_prompt"] == "lá cây của lớp cô Hoa"


async def test_image_request_accepts_only_scene_and_sticker(client, normal_user, user_headers, db_session):
    lecture = Lecture(
        user_id=normal_user.id, title="A", deck_json={"deck_title": "A", "slides": [_slide(1)]}
    )
    db_session.add(lecture)
    await db_session.commit()
    body = {"slides": [{"slide_id": "s1", "kind": "motif"}]}
    response = await client.post(f"{LECTURES}/{lecture.id}/images", headers=user_headers, json=body)
    assert response.status_code == 422


# --- Đổi hình khác thì không còn là hình trong kho ---


@pytest.mark.parametrize("action", ["upload", "remove", "figure"])
async def test_other_image_drops_the_library_link(
    client, db_session, normal_user, user_headers, monkeypatch, action
):
    slide = _slide(1, image_key="lectures/x.png", image_source="ai", visual_element_id="e1")
    lecture = Lecture(
        user_id=normal_user.id, title="A", deck_json={"deck_title": "A", "slides": [slide]}
    )
    db_session.add(lecture)
    await db_session.commit()
    url = f"{LECTURES}/{lecture.id}/slides/s1"
    if action == "upload":
        files = {"file": ("a.png", make_image(), "image/png")}
        response = await client.put(f"{url}/image", headers=user_headers, files=files)
    elif action == "remove":
        response = await client.delete(f"{url}/image", headers=user_headers)
    else:

        async def draw(*_args: Any) -> str:
            return "lectures/figure.png"

        monkeypatch.setattr(slide_images, "draw_figure", draw)
        body = {"content_version": 1, "figure": {"kind": "function_graph", "expression": "x^2"}}
        response = await client.put(f"{url}/figure", headers=user_headers, json=body)

    assert response.status_code == 200, response.text
    assert response.json()["deck"]["slides"][0]["visual_element_id"] is None


def test_rewriting_the_text_keeps_the_library_link():
    assert "visual_element_id" in KEPT_FIELDS


# --- Ảnh PNG của slide ---


def test_png_slide_keeps_transparent_background():
    sticker = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    sticker.paste((255, 0, 0, 255), (150, 100, 250, 200))
    buffer = io.BytesIO()
    sticker.save(buffer, "PNG")

    png = SlideRenderer().render_slide_png(
        slide=SlideSpec(slide_number=1, title="Tim", bullets=["Một ý"]),
        theme=resolve_theme("modern_light"),
        deck_title="Bài",
        total_slides=1,
        generated_image_bytes=buffer.getvalue(),
    )

    area = Image.open(io.BytesIO(png)).convert("RGB").crop((640, 170, 1280, 570))
    colors = {color: count for count, color in area.getcolors(maxcolors=area.width * area.height)}
    assert colors.get((255, 0, 0), 0) > 5000
    assert colors.get((0, 0, 0), 0) == 0
