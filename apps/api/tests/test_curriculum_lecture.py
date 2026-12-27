"""Nối chương trình dạy vào bài giảng và dàn ý (PR-FLOW-12)."""

import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.curricula.models import Curriculum, CurriculumItem, CurriculumStatus
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture
from app.domains.lectures.outline_rules import lesson_structure_of
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS
from app.domains.lectures.standards_check import LessonActivity
from tests.test_outline_flow import LECTURES, _create, _material, _patch

GENERAL = lesson_structure_of(BUILTIN_SUBJECT_PACKS["general"])
# Chỉ luyện tập, khác hẳn khung của gói general.
FRAME = [{"activity": "practice", "label": "Luyện", "time_share": 1.0}]
PRACTICE = [LessonActivity.model_validate(a) for a in FRAME]


async def _curriculum(
    db: AsyncSession,
    owner: User,
    *items: dict[str, Any],
    status: CurriculumStatus = CurriculumStatus.READY,
    public: bool = False,
    structure: list[dict] | None = None,
) -> Curriculum:
    curriculum = Curriculum(
        user_id=owner.id,
        name="Chương trình",
        grade_level="Lớp 10",
        status=status,
        is_public=public,
        lesson_structure=structure,
    )
    curriculum.items = [
        CurriculumItem(
            item_index=index,
            **{"lesson_title": f"Bài {index}", "periods": 2, "objectives": [f"Mục {index}"]} | item,
        )
        for index, item in enumerate(items or ({},))
    ]
    db.add(curriculum)
    await db.commit()
    return curriculum


def _count(lecture: dict) -> int:
    return lecture["render_options"]["slide"]["target_slide_count"]


def _pages(lecture: dict) -> tuple[int | None, int | None]:
    return lecture["source_page_start"], lecture["source_page_end"]


async def test_create_copies_only_fields_not_sent(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    material = await _material(db_session, normal_user, pages=100, read=())
    curriculum = await _curriculum(
        db_session,
        normal_user,
        {"lesson_title": "Đ" * 255, "objectives": ["  ", " Nêu được A "], "page_label": "84-88"},
        structure=FRAME,
    )
    item = str(curriculum.items[0].id)

    filled = await _create(
        client, user_headers, curriculum_item_id=item, material_id=str(material.id), title=" "
    )
    assert filled["title"] == "Đ" * 200
    assert filled["grade_level"] == "Lớp 10"
    assert filled["objectives"] == ["Nêu được A"]
    assert filled["duration_minutes"] == 90
    assert filled["curriculum_item_id"] == item
    assert _pages(filled) == (84, 88)
    assert _count(filled) is None

    kept = await _create(
        client,
        user_headers,
        curriculum_item_id=item,
        material_id=str(material.id),
        title="Của tôi",
        grade_level="",
        objectives=[],
        duration_minutes=45,
        source_page_start=None,
        source_page_end=None,
    )
    assert (kept["title"], kept["grade_level"], kept["objectives"]) == ("Của tôi", "", [])
    assert kept["duration_minutes"] == 45
    assert _pages(kept) == (None, None)


@pytest.mark.parametrize(("periods", "minutes"), [(None, 45), (1, 45), (6, 240), (999, 240)])
async def test_periods_become_minutes_within_limits(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    periods: int | None,
    minutes: int,
):
    curriculum = await _curriculum(db_session, normal_user, {"periods": periods})

    lecture = await _create(client, user_headers, curriculum_item_id=str(curriculum.items[0].id))

    assert lecture["duration_minutes"] == minutes


@pytest.mark.parametrize(
    ("label", "pages"),
    [
        ("tr. 84–88", (84, 88)),
        ("Trang 84 - 88", (84, 88)),
        ("84", (84, 84)),
        (None, (None, None)),
        ("84, 90", (None, None)),
        ("chương 2", (None, None)),
        ("0-3", (None, None)),
        ("88-84", (None, None)),
        ("99-101", (None, None)),
        ("1-31", (None, None)),
    ],
)
async def test_page_label_suggests_only_valid_ranges(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    label: str | None,
    pages: tuple,
):
    material = await _material(db_session, normal_user, pages=100, read=())
    curriculum = await _curriculum(db_session, normal_user, {"page_label": label})

    lecture = await _create(
        client,
        user_headers,
        curriculum_item_id=str(curriculum.items[0].id),
        material_id=str(material.id),
    )

    assert _pages(lecture) == pages


async def test_only_own_or_public_ready_curriculum_can_be_linked(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    admin_user: User,
    user_headers: dict,
):
    mine_draft = await _curriculum(db_session, normal_user, status=CurriculumStatus.DRAFT)
    private = await _curriculum(db_session, admin_user)
    public_draft = await _curriculum(
        db_session, admin_user, status=CurriculumStatus.DRAFT, public=True
    )
    public = await _curriculum(db_session, admin_user, public=True)
    lecture = await _create(client, user_headers)

    not_found = "Không tìm thấy bài trong chương trình."
    not_ready = "Chương trình chưa được duyệt. Hãy duyệt bảng trước khi dùng."
    for curriculum, message in (
        (mine_draft, not_ready),
        (private, not_found),
        (public_draft, not_found),
    ):
        item = str(curriculum.items[0].id)
        created = await client.post(
            LECTURES, headers=user_headers, json={"curriculum_item_id": item}
        )
        patched = await _patch(client, user_headers, lecture, curriculum_item_id=item)
        for response in (created, patched):
            assert response.status_code == 409
            detail = response.json()["detail"]
            assert (detail["code"], detail["message"]) == ("curriculum_unavailable", message)

    item = str(public.items[0].id)
    assert (await _create(client, user_headers, curriculum_item_id=item))["title"] == "Bài 0"


async def test_patch_linking_replaces_unsent_fields_and_unlinking_keeps_them(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    material = await _material(db_session, normal_user, pages=100, read=())
    curriculum = await _curriculum(
        db_session,
        normal_user,
        {"page_label": "10-12"},
        {"objectives": [], "periods": 1, "page_label": "không rõ"},
    )
    first, second = (str(item.id) for item in curriculum.items)
    lecture = await _create(
        client, user_headers, material_id=str(material.id), objectives=["Tự nhập"]
    )

    linked = (
        await _patch(client, user_headers, lecture, curriculum_item_id=first, title="Giữ")
    ).json()
    assert (linked["title"], linked["grade_level"], linked["objectives"]) == (
        "Giữ",
        "Lớp 10",
        ["Mục 0"],
    )
    assert linked["duration_minutes"] == 90
    assert _pages(linked) == (10, 12)

    switched = (await _patch(client, user_headers, linked, curriculum_item_id=second)).json()
    assert (switched["title"], switched["objectives"]) == ("Bài 1", [])
    assert switched["duration_minutes"] == 45
    assert _pages(switched) == (10, 12)

    # Gửi lại đúng bài đang gắn thì không chép đè phần đã sửa.
    edited = (
        await _patch(client, user_headers, switched, title="Sửa", curriculum_item_id=second)
    ).json()
    again = (await _patch(client, user_headers, edited, curriculum_item_id=second)).json()
    assert again["title"] == "Sửa"

    unlinked = (await _patch(client, user_headers, again, curriculum_item_id=None)).json()
    assert unlinked["curriculum_item_id"] is None
    assert (unlinked["title"], unlinked["grade_level"]) == ("Sửa", "Lớp 10")


async def test_attaching_material_later_suggests_pages(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    material = await _material(db_session, normal_user, pages=100, read=())
    other = await _material(db_session, normal_user, pages=100, read=())
    curriculum = await _curriculum(db_session, normal_user, {"page_label": "84-88"})
    item = str(curriculum.items[0].id)
    lecture = await _create(client, user_headers, curriculum_item_id=item)

    attached = (await _patch(client, user_headers, lecture, material_id=str(material.id))).json()
    assert _pages(attached) == (84, 88)

    chosen = (
        await _patch(client, user_headers, attached, source_page_start=1, source_page_end=2)
    ).json()
    renamed = (await _patch(client, user_headers, chosen, title="Mới")).json()
    assert _pages(renamed) == (1, 2)

    sent = (
        await _patch(
            client,
            user_headers,
            renamed,
            material_id=str(other.id),
            source_page_start=None,
            source_page_end=None,
        )
    ).json()
    assert _pages(sent) == (None, None)


async def test_linking_keeps_the_page_range_sent_with_it(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    """Web gửi lại khoảng trang đang lưu khi đổi bài, để trang không bị đổi ngầm."""
    material = await _material(db_session, normal_user, pages=100, read=())
    curriculum = await _curriculum(
        db_session, normal_user, {"page_label": "84-88"}, {"page_label": "10-12"}
    )
    lecture = await _create(client, user_headers, material_id=str(material.id))

    for item, pages in zip(curriculum.items, ((None, None), (3, 5)), strict=True):
        response = await _patch(
            client,
            user_headers,
            lecture,
            curriculum_item_id=str(item.id),
            source_page_start=pages[0],
            source_page_end=pages[1],
        )
        assert response.status_code == 200, response.text
        lecture = response.json()
        assert _pages(lecture) == pages


async def test_lecture_tells_its_curriculum_id_but_not_private_content(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    admin_user: User,
    user_headers: dict,
):
    curriculum = await _curriculum(db_session, admin_user, public=True)
    item, curriculum_id = str(curriculum.items[0].id), str(curriculum.id)
    lecture = await _create(client, user_headers)
    assert lecture["curriculum_id"] is None
    linked = (await _patch(client, user_headers, lecture, curriculum_item_id=item)).json()
    assert linked["curriculum_id"] == curriculum_id

    curriculum.is_public = False
    await db_session.commit()
    detail = await client.get(f"{LECTURES}/{lecture['id']}", headers=user_headers)
    assert detail.json()["curriculum_id"] == curriculum_id
    hidden = await client.get(f"/api/v1/curricula/{curriculum_id}", headers=user_headers)
    assert hidden.status_code == 404


async def _outline_frame(db: AsyncSession, lecture_id: str) -> list[str]:
    """Chạy đề xuất dàn ý và trả loại hoạt động của các phần."""

    async def ignore(event: str, data: dict) -> None:
        pass

    lecture = await db.get_one(Lecture, uuid.UUID(lecture_id))
    sections, _ = await LectureComposer().propose_outline(db=db, lecture=lecture, on_event=ignore)
    return [section.activity for section in sections]


@pytest.mark.parametrize("change", ["private", "draft", "own_draft", "deleted"])
async def test_lost_curriculum_falls_back_to_pack_and_does_not_block_editing(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    admin_user: User,
    user_headers: dict,
    change: str,
):
    material = await _material(db_session, normal_user)
    owner = normal_user if change == "own_draft" else admin_user
    curriculum = await _curriculum(db_session, owner, public=True, structure=FRAME)
    item = str(curriculum.items[0].id)
    lecture = await _create(
        client, user_headers, curriculum_item_id=item, material_id=str(material.id)
    )
    assert await _outline_frame(db_session, lecture["id"]) == ["practice"]

    if change == "private":
        curriculum.is_public = False
    elif change.endswith("draft"):
        curriculum.status = CurriculumStatus.DRAFT
    else:
        await db_session.delete(curriculum)
    await db_session.commit()
    saved = await db_session.get_one(Lecture, uuid.UUID(lecture["id"]))
    await db_session.refresh(saved)

    general = [a.activity for a in GENERAL]
    assert await _outline_frame(db_session, lecture["id"]) == general
    # Web gửi lại id đang gắn, đổi học liệu và thời lượng: vẫn lưu được.
    other = await _material(db_session, normal_user)
    body: dict[str, Any] = {"material_id": str(other.id), "duration_minutes": 70}
    if change != "deleted":
        body["curriculum_item_id"] = item
    response = await _patch(client, user_headers, lecture, **body)
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Bài 0"
