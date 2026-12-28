"""Đoạn tài liệu gốc của một slide, để giáo viên đối chiếu (PR-FE-12)."""

import uuid

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User, UserRole
from app.domains.lectures.models import Lecture, LectureStatus
from app.domains.materials.models import LearningMaterial, MaterialSection
from tests.conftest import auth_headers

LECTURES = "/api/v1/lectures"


async def _lecture(db: AsyncSession, user: User, *source_ids: str, **fields: object) -> Lecture:
    """Tài liệu ba trang, mỗi trang một mục; bài có một slide ghi nguồn là `source_ids`."""
    material = LearningMaterial(
        user_id=user.id, filename="a.pdf", content_type="x", file_size=1, storage_key="x"
    )
    db.add(material)
    await db.flush()
    db.add_all(
        MaterialSection(
            material_id=material.id,
            section_code=f"sec_{page:02d}",
            section_index=page,
            heading=f"Mục {page}",
            content=f"Nội dung trang {page}.",
            page_start=page,
            page_end=page,
        )
        for page in (1, 2, 3)
    )
    slide = {
        "slide_id": "s1",
        "slide_number": 1,
        "title": "Ý 1",
        "source_section_ids": list(source_ids),
    }
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        material_id=material.id,
        status=LectureStatus.SLIDES_READY,
        deck_json={"deck_title": "Bộ", "slides": [slide]},
        **fields,
    )
    db.add(lecture)
    await db.commit()
    return lecture


def _url(lecture: Lecture, slide_id: str = "s1") -> str:
    return f"{LECTURES}/{lecture.id}/slides/{slide_id}/sources"


async def test_sources_come_in_document_order(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user, "sec_03", "sec_01", "sec_99")

    response = await client.get(_url(lecture), headers=user_headers)

    assert response.status_code == 200, response.text
    assert response.json() == [
        {
            "section_code": f"sec_{page:02d}",
            "heading": f"Mục {page}",
            "page_start": page,
            "page_end": page,
            "content": f"Nội dung trang {page}.",
        }
        for page in (1, 3)
    ]


async def test_pages_outside_the_lecture_are_not_shown(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(
        db_session, normal_user, "sec_01", "sec_02", source_page_start=2, source_page_end=3
    )

    sources = (await client.get(_url(lecture), headers=user_headers)).json()

    assert [source["section_code"] for source in sources] == ["sec_02"]


async def test_slide_without_sources_or_material_gives_an_empty_list(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    no_source = await _lecture(db_session, normal_user)
    no_material = await _lecture(db_session, normal_user, "sec_01")
    no_material.material_id = None
    await db_session.commit()

    for lecture in (no_source, no_material):
        response = await client.get(_url(lecture), headers=user_headers)
        assert (response.status_code, response.json()) == (200, [])


async def test_only_viewers_of_the_lecture_can_read_sources(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    admin_headers: dict,
):
    lecture = await _lecture(db_session, normal_user, "sec_01")
    stranger = User(email=f"{uuid.uuid4()}@example.com", hashed_password="x", role=UserRole.USER)
    db_session.add(stranger)
    await db_session.commit()

    async def status(headers: dict, slide_id: str = "s1") -> int:
        return (await client.get(_url(lecture, slide_id), headers=headers)).status_code

    assert await status(auth_headers(stranger)) == 404
    assert await status({}) == 401
    assert await status(user_headers, "khong-co") == 404
    assert await status(admin_headers) == 200


async def test_lecture_detail_does_not_carry_the_section_text(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user, "sec_01")
    await db_session.refresh(lecture, ["jobs"])

    detail = (await client.get(f"{LECTURES}/{lecture.id}", headers=user_headers)).json()

    assert len(detail["source_sections"]) == 3
    assert all("content" not in section for section in detail["source_sections"])
