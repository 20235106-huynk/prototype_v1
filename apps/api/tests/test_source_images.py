"""Composer đưa hình gốc trong tài liệu lên slide (PR-PIPE-10)."""

import json
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.storage import LocalStorageProvider, get_private_storage
from app.domains.auth.models import User
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import OutlineSection
from app.domains.lectures.source import lesson_sections
from app.domains.materials.models import LearningMaterial, MaterialImage
from app.media.slide_spec import SlideSpec
from tests.test_outline_flow import _material


async def _picture(
    db: AsyncSession, material: LearningMaterial, page: int, section: int | None = None
) -> str:
    """Hình ở trang `page`, mặc định thuộc mục sec_0<page>; trả khóa file nguồn."""
    key = f"materials/{material.user_id}/{material.id}/images/p{page}-{section}.png"
    await get_private_storage().upload_bytes(key, f"hình {page}".encode())
    db.add(
        MaterialImage(
            material_id=material.id,
            section_code=f"sec_{section or page:02d}",
            page_label=f"Page {page}",
            storage_key=key,
            width=400,
            height=300,
        )
    )
    await db.flush()
    return key


async def _lesson(
    db: AsyncSession, user: User, *, owner: User | None = None, **fields: Any
) -> tuple[Lecture, list[str]]:
    """Bài dùng tài liệu 3 trang, mỗi trang một hình."""
    material = await _material(db, owner or user)
    keys = [await _picture(db, material, page) for page in (1, 2, 3)]
    fields = {"title": "Quang hợp", "subject_pack": "general", "language": "vi"} | fields
    lecture = Lecture(user_id=user.id, material_id=material.id, objectives=[], **fields)
    db.add(lecture)
    await db.flush()
    return lecture, keys


def _section(code: str, slides: int = 3) -> OutlineSection:
    return OutlineSection(
        title=f"Phần {code}", minutes=10, slide_count=slides, source_section_ids=[code]
    )


async def _write(db: AsyncSession, lecture: Lecture, *sections: OutlineSection) -> list[SlideSpec]:
    async def ignore(event: str, data: dict) -> None:
        pass

    deck, _ = await LectureComposer().write_slides(
        db=db, lecture=lecture, outline=list(sections), on_event=ignore
    )
    return deck.slides


def _with_picture(slides: list[SlideSpec]) -> list[SlideSpec]:
    return [s for s in slides if s.image_key]


def _fake_llm(monkeypatch: pytest.MonkeyPatch, *drafts: list[dict]) -> list[str]:
    """LLM giả trả lần lượt từng bản nháp. Trả các prompt soạn slide đã gửi."""
    replies = list(drafts)
    prompts: list[str] = []

    async def create(**kwargs: Any) -> Any:
        prompts.append(kwargs["messages"][1]["content"])
        slides = [{"title": "T"} | slide for slide in replies.pop(0)]
        message = SimpleNamespace(content=json.dumps({"slides": slides}))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    original = LectureComposer.__init__

    def init(self: LectureComposer) -> None:
        original(self)
        completions = SimpleNamespace(create=create)
        self._client = SimpleNamespace(chat=SimpleNamespace(completions=completions))

    monkeypatch.setattr(LectureComposer, "__init__", init)
    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
    monkeypatch.setattr(settings, "ENABLE_GROUNDING_VERIFIER", False)
    return prompts


async def test_mock_copies_first_section_picture_to_the_lecture(
    db_session: AsyncSession, normal_user: User
):
    lecture, keys = await _lesson(db_session, normal_user)

    slides = await _write(db_session, lecture, _section("sec_02"))

    [slide] = _with_picture(slides)
    assert (slide.layout, slide.image_source, slide.image_prompt) == ("image_split", "material", None)
    assert slide.image_hint
    assert slide.image_key.startswith(f"lectures/{lecture.id}/visuals/")
    assert await get_private_storage().download_bytes(slide.image_key) == "hình 2".encode()

    # Soạn lại ra cùng một file.
    again = _with_picture(await _write(db_session, lecture, _section("sec_02")))
    assert [s.image_key for s in again] == [slide.image_key]
    assert slide.image_key != keys[1]


async def test_only_offered_ids_in_visible_layouts_are_used_once(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "AGENT_CHAPTER_BATCH_SIZE", 1)
    lecture, _ = await _lesson(db_session, normal_user)
    wanted = {"material_image": "img_1", "image_prompt": "p", "image_hint": "h"}
    prompts = _fake_llm(
        monkeypatch,
        [
            {"layout": "title"} | wanted,
            {"layout": "two_column"} | wanted,
            {"layout": "bullets", "material_image": "img_2"},  # hình của mục khác
            {"layout": "code_walkthrough", "material_image": "[img_1]"},
            {"layout": "summary"} | wanted,  # đã dùng ở slide trên
        ],
        [{"layout": "image_split"} | wanted],  # đã dùng ở phần trước
    )

    slides = await _write(db_session, lecture, _section("sec_01", 5), _section("sec_01", 1))

    assert [bool(s.image_key) for s in slides] == [False, False, False, True, False, False]
    for slide in slides[:2] + slides[4:]:
        assert (slide.image_prompt, slide.image_hint, slide.image_source) == ("p", "h", None)
    listed = prompts[0].split("HÌNH GỐC TRONG TÀI LIỆU:\n<tai_lieu>\n")[1]
    assert listed.startswith("img_1 | mục sec_01 | Page 1 | 400x300 | gần đoạn: Trang 1. Nội dung")
    assert "\n</tai_lieu>\n" in listed and "img_2" not in listed
    assert "HÌNH GỐC" not in prompts[1]


@pytest.mark.parametrize("case", ["no_images", "other_owner", "outside_pages"])
async def test_pictures_that_must_not_be_used(
    db_session: AsyncSession, normal_user: User, admin_user: User, case: str
):
    fields: dict[str, Any] = {
        "no_images": {"include_images": False},
        "other_owner": {"owner": admin_user},
        # sec_01 nằm ngoài khoảng trang: nguồn rơi về trang 2, chỉ hình trang 2 được dùng.
        "outside_pages": {"source_page_start": 2, "source_page_end": 2},
    }[case]
    lecture, _ = await _lesson(db_session, normal_user, **fields)

    slides = await _write(db_session, lecture, _section("sec_01"))

    used = [await get_private_storage().download_bytes(s.image_key) for s in _with_picture(slides)]
    assert used == (["hình 2".encode()] if case == "outside_pages" else [])


async def test_only_the_kept_draft_copies_files(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    lecture, keys = await _lesson(db_session, normal_user)
    copied: list[str] = []

    async def copy(self: LocalStorageProvider, source: str, target: str) -> str:
        copied.append(source)
        return target

    monkeypatch.setattr(LocalStorageProvider, "copy_key", copy)
    _fake_llm(
        monkeypatch,
        [{"material_image": "img_1"}],  # thiếu slide nên viết tiếp
        [{"material_image": "img_2", "replaces": 1}, {}],
    )
    monkeypatch.setattr(settings, "AGENT_MAX_REVISION_LOOPS", 2)
    section = OutlineSection(
        title="P", minutes=10, slide_count=2, source_section_ids=["sec_01", "sec_02"]
    )

    await _write(db_session, lecture, section)

    assert copied == [keys[1]]


async def test_copy_failure_keeps_the_placeholder(
    db_session: AsyncSession,
    normal_user: User,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
):
    lecture, _ = await _lesson(db_session, normal_user)

    async def fail(self: LocalStorageProvider, source: str, target: str) -> str:
        raise OSError("đầy đĩa")

    monkeypatch.setattr(LocalStorageProvider, "copy_key", fail)

    slides = await _write(db_session, lecture, _section("sec_02"))

    assert not _with_picture(slides)
    [slide] = [s for s in slides if s.layout == "image_split"]
    assert slide.image_prompt and slide.image_hint and slide.image_source is None
    assert "Could not copy image" in caplog.text


async def test_images_off_ignores_the_ids_from_llm(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    lecture, _ = await _lesson(db_session, normal_user, include_images=False)
    prompts = _fake_llm(monkeypatch, [{"material_image": "img_1"}])

    slides = await _write(db_session, lecture, _section("sec_01", 1))

    assert not _with_picture(slides) and "HÌNH GỐC" not in prompts[0]


async def test_page_range_also_limits_pictures_of_a_wider_section(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    """Mục đọc bằng sidecar phủ nhiều trang: hình ngoài khoảng trang của bài vẫn bị loại."""
    lecture, _ = await _lesson(db_session, normal_user, source_page_start=2, source_page_end=2)
    material = await db_session.get_one(LearningMaterial, lecture.material_id)
    await _picture(db_session, material, 1, section=2)
    [wide] = await lesson_sections(db_session, lecture)
    wide.page_start = 1
    await db_session.flush()
    prompts = _fake_llm(monkeypatch, [{}])

    await _write(db_session, lecture, _section("sec_02", 1))

    assert "| Page 2 |" in prompts[0] and "| Page 1 |" not in prompts[0]
