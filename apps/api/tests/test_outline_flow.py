"""Bài nháp, lưu dàn ý, lần chạy đề xuất dàn ý và luồng SSE (PR-FLOW-03)."""

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from typing import Any

import anyio
import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import redis as core_redis
from app.core.config import settings
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import routes_lecture, runs
from app.domains.lectures.composer import ChapterBlueprint, LectureComposer
from app.domains.lectures.editing import lock_for_edit
from app.domains.lectures.models import (
    CustomSubjectPack,
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.outline_rules import (
    sanitize_outline,
    slide_rooms,
)
from app.domains.lectures.schemas import OutlineSection
from app.domains.lectures.source import slides_source_hash
from app.domains.materials.models import LearningMaterial, MaterialSection
from app.media.slide_spec import SlideDeckSpec
from app.workers import common
from app.workers.runs import outline as outline_worker

Sessions = async_sessionmaker[AsyncSession]
LECTURES = "/api/v1/lectures"
DECK = {"deck_title": "Cũ", "slides": [{"slide_id": "s1", "slide_number": 1, "title": "Mở đầu"}]}


class Events:
    """Thay cho Redis: ghi lại hàng đợi và sự kiện."""

    def __init__(self) -> None:
        self.jobs: list[str] = []
        self.sent: list[tuple[str, dict]] = []

    async def enqueue_job(self, name: str, job_id: str, *, _job_id: str) -> None:
        self.jobs.append(name)

    async def publish(self, lecture_id: str, event: str, data: dict) -> None:
        self.sent.append((event, data))

    def names(self) -> list[str]:
        return [name for name, _ in self.sent]


@pytest.fixture
def events(monkeypatch: pytest.MonkeyPatch) -> Events:
    fake = Events()

    async def get_pool() -> Events:
        return fake

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    monkeypatch.setattr(runs, "publish_lecture_event", fake.publish)
    monkeypatch.setattr(common, "publish_lecture_event", fake.publish)
    return fake


@pytest.fixture
def sessions(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> Sessions:
    monkeypatch.setattr(common, "AsyncSessionLocal", real_sessions)
    monkeypatch.setattr(outline_worker, "AsyncSessionLocal", real_sessions)
    return real_sessions


async def _material(
    db: AsyncSession, user: User, *, pages: int = 3, read: tuple[int, ...] = (1, 2, 3), **fields
) -> LearningMaterial:
    """Tài liệu `pages` trang, mỗi trang đã đọc là một mục sec_NN mang đúng số trang."""
    fields = {"filename": "Bài 12. Quang hợp.pdf"} | fields
    material = LearningMaterial(
        user_id=user.id,
        content_type="application/pdf",
        file_size=1,
        storage_key="x",
        page_count=pages,
        pages_read=[{"page_start": n, "page_end": n} for n in read],
        **fields,
    )
    material.sections = [
        MaterialSection(
            section_code=f"sec_{n:02d}",
            section_index=n,
            heading=f"Trang {n}",
            page_start=n,
            page_end=n,
            content=f"Nội dung trang {n}.",
        )
        for n in read
    ]
    db.add(material)
    await db.commit()
    return material


async def _create(client: httpx.AsyncClient, headers: dict, **body: Any) -> dict:
    response = await client.post(LECTURES, headers=headers, json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def _patch(client: httpx.AsyncClient, headers: dict, lecture: dict, **body: Any):
    body = {"content_version": lecture["content_version"]} | body
    return await client.patch(f"{LECTURES}/{lecture['id']}", headers=headers, json=body)


def _section(**fields: Any) -> dict:
    return {"title": "Phần", "minutes": 45, "slide_count": 5} | fields


async def _put(client: httpx.AsyncClient, headers: dict, lecture: dict, *sections: dict):
    return await client.put(
        f"{LECTURES}/{lecture['id']}/outline",
        headers=headers,
        json={
            "content_version": lecture["content_version"],
            "sections": list(sections) or [_section()],
        },
    )


# --- Bài nháp -----------------------------------------------------------------------------------


async def test_create_draft_without_material(
    client: httpx.AsyncClient, normal_user: User, user_headers: dict
):
    lecture = await _create(client, user_headers, title="   ")

    assert lecture["title"] == "Bài giảng chưa đặt tên"
    assert lecture["status"] == "draft"
    assert lecture["content_version"] == 1
    assert lecture["render_options"]["slide"]["target_slide_count"] is None
    assert (lecture["outline"], lecture["outline_outdated"]) == (None, False)
    assert normal_user.credit_balance == 30


async def test_create_takes_title_from_file_and_reports_missing_inputs(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    material = await _material(db_session, normal_user)

    lecture = await _create(client, user_headers, material_id=str(material.id))
    chosen = await _create(
        client, user_headers, render_options={"slide": {"target_slide_count": 7}}
    )

    assert lecture["title"] == "Bài 12. Quang hợp"
    assert lecture["missing_inputs"]
    assert chosen["missing_inputs"] == []
    assert chosen["render_options"]["slide"]["target_slide_count"] == 7
    listed = await client.get(LECTURES, headers=user_headers)
    assert len(listed.json()) == 2 and "missing_inputs" not in listed.json()[0]


async def test_create_rejects_others_material_and_pack(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    admin_user: User,
    user_headers: dict,
):
    material = await _material(db_session, admin_user)
    pack = CustomSubjectPack(
        user_id=admin_user.id,
        slug=f"custom-{uuid.uuid4().hex[:8]}",
        name="Riêng",
        pedagogical_framework="Bloom",
        slide_blueprint_rules="x" * 10,
        teacher_style_guidelines="x" * 10,
    )
    db_session.add(pack)
    await db_session.commit()

    async def post(**body: Any) -> int:
        return (await client.post(LECTURES, headers=user_headers, json=body)).status_code

    assert await post(material_id=str(material.id)) == 404
    assert await post(subject_pack=pack.slug) == 422
    assert await post(subject_pack="khong-co") == 422
    assert await post(curriculum_item_id=str(uuid.uuid4())) == 404
    mine = await _create(client, user_headers)
    assert (await _patch(client, user_headers, mine, material_id=str(material.id))).status_code == 404
    assert (await _patch(client, user_headers, mine, subject_pack=pack.slug)).status_code == 422


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"source_page_start": 1}, "cả trang đầu và trang cuối"),
        ({"source_page_start": 3, "source_page_end": 2}, "đứng trước"),
        ({"source_page_start": 30, "source_page_end": 41}, "chỉ có 40 trang"),
        ({"source_page_start": 1, "source_page_end": 31}, "tối đa 30 trang"),
        ({"material_id": None, "source_page_start": 1, "source_page_end": 2}, "chia trang"),
    ],
)
async def test_invalid_page_range(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    body: dict,
    message: str,
):
    material = await _material(db_session, normal_user, pages=40, read=())
    body = {"material_id": str(material.id)} | body

    created = await client.post(LECTURES, headers=user_headers, json=body)
    draft = await _create(client, user_headers, material_id=str(material.id))
    patched = await _patch(client, user_headers, draft, **body)

    for response in (created, patched):
        assert response.status_code == 422, response.text
        assert message in response.json()["detail"]


async def test_patch_changes_only_sent_fields(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    material = await _material(db_session, normal_user, pages=40, read=())
    other = await _material(db_session, normal_user)
    lecture = await _create(
        client,
        user_headers,
        material_id=str(material.id),
        source_page_start=8,
        source_page_end=9,
        grade_level="Lớp 10",
    )

    renamed = (await _patch(client, user_headers, lecture, title=" Mới ")).json()
    assert (renamed["title"], renamed["grade_level"], renamed["source_page_start"]) == (
        "Mới",
        "Lớp 10",
        8,
    )
    assert renamed["content_version"] == 2

    for field in ("title", "grade_level", "duration_minutes", "render_options"):
        assert (await _patch(client, user_headers, renamed, **{field: None})).status_code == 422
    assert (await _patch(client, user_headers, renamed, title="  ")).status_code == 422

    moved = (await _patch(client, user_headers, renamed, material_id=str(other.id))).json()
    assert (moved["source_page_start"], moved["source_page_end"]) == (None, None)
    removed = (await _patch(client, user_headers, moved, material_id=None)).json()
    assert removed["material_id"] is None


async def test_slide_count_is_open_until_teacher_sets_it(
    client: httpx.AsyncClient, user_headers: dict
):
    async def patch(lecture: dict, **fields: Any) -> dict:
        return (await _patch(client, user_headers, lecture, **fields)).json()

    def count(body: dict) -> int | None:
        return body["render_options"]["slide"]["target_slide_count"]

    lecture = await patch(await _create(client, user_headers), duration_minutes=70)
    assert count(lecture) is None

    chosen = await patch(lecture, render_options={"slide": {"target_slide_count": 9}})
    kept = await patch(chosen, duration_minutes=45)
    themed = await patch(kept, render_options={"slide": {"theme_name": None}})
    assert [count(x) for x in (chosen, kept, themed)] == [9, 9, 9]

    too_many = {"slide": {"target_slide_count": settings.MAX_DECK_SLIDES + 1}}
    assert (
        await _patch(client, user_headers, themed, render_options=too_many)
    ).status_code == 422
    created = await client.post(LECTURES, headers=user_headers, json={"render_options": too_many})
    assert created.status_code == 422 and "tối đa" in created.json()["detail"]

    # Gửi null là trả về tự động.
    assert count(await patch(themed, render_options={"slide": {"target_slide_count": None}})) is None


def test_slide_rooms_share_the_safety_limit(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "MAX_DECK_SLIDES", 30)

    def rooms(*sections: tuple[int, int | None]) -> list[int]:
        return slide_rooms(
            [OutlineSection(title="A", minutes=m, slide_count=c) for m, c in sections]
        )

    assert rooms((10, None), (20, None)) == [10, 20]
    assert rooms((10, 6), (0, None), (20, None)) == [6, 1, 23]
    assert rooms((5, 2), (5, 3)) == [2, 3]
    assert rooms((5, 30), (5, None)) == [30, 1]


async def test_lecture_title_fits_deck_title(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    material = await _material(db_session, normal_user, filename="a" * 250 + ".pdf")

    lecture = await _create(client, user_headers, material_id=str(material.id))
    too_long = await client.post(LECTURES, headers=user_headers, json={"title": "a" * 201})

    assert len(lecture["title"]) == 200
    assert SlideDeckSpec.model_validate(DECK | {"deck_title": lecture["title"]})
    assert too_long.status_code == 422


# --- Lưu dàn ý ----------------------------------------------------------------------------------


async def test_save_outline_and_outdated_flags(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    material = await _material(db_session, normal_user)
    lecture = await _create(
        client,
        user_headers,
        material_id=str(material.id),
        source_page_start=1,
        source_page_end=2,
    )

    saved = await _put(client, user_headers, lecture, _section(source_section_ids=["sec_02"]))
    assert saved.status_code == 200, saved.text
    saved = saved.json()
    assert (saved["status"], saved["content_version"], saved["outline_outdated"]) == (
        "outline_ready",
        2,
        False,
    )

    changed = (await _patch(client, user_headers, saved, teaching_goals="Khác")).json()
    assert changed["outline_outdated"] is True
    assert changed["outline"] == saved["outline"]

    row = await db_session.get_one(Lecture, uuid.UUID(lecture["id"]))
    row.status = LectureStatus.SLIDES_READY
    row.deck_json = DECK
    row.slides_source_hash = slides_source_hash(row.outline_json)
    await db_session.commit()
    # Request thật dùng phiên riêng nên không thấy đối tượng test đã nạp thiếu jobs.
    db_session.expunge_all()
    before = (await client.get(f"{LECTURES}/{row.id}", headers=user_headers)).json()
    assert before["slides_outdated"] is False
    assert before["missing_outputs"]

    after = (await _put(client, user_headers, before, _section(title="Khác"))).json()
    assert (after["status"], after["slides_outdated"], after["outline_outdated"]) == (
        "slides_ready",
        True,
        False,
    )
    assert after["deck"] == before["deck"]


@pytest.mark.parametrize(
    ("sections", "message"),
    [
        ([_section(slide_count=40), _section(slide_count=21)], "tối đa 60 slide"),
        ([_section(slide_count=60), _section(slide_count=None)], "ít nhất 61"),
        ([_section(source_section_ids=["sec_99"])], "sec_99"),
        ([_section(source_section_ids=["sec_03"])], "sec_03"),  # ngoài khoảng trang
    ],
)
async def test_save_outline_rejects(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    sections: list[dict],
    message: str,
):
    material = await _material(db_session, normal_user)
    lecture = await _create(
        client,
        user_headers,
        material_id=str(material.id),
        source_page_start=1,
        source_page_end=2,
    )

    response = await _put(client, user_headers, lecture, *sections)

    assert response.status_code == 422, response.text
    assert message in response.json()["detail"]


async def test_second_tab_with_old_version_is_rejected(
    client: httpx.AsyncClient, user_headers: dict
):
    lecture = await _create(client, user_headers)

    assert (await _put(client, user_headers, lecture)).status_code == 200
    for response in (
        await _put(client, user_headers, lecture, _section(title="Tab hai")),
        await _patch(client, user_headers, lecture, title="Tab hai"),
    ):
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "version_conflict"


async def test_concurrent_saves_wait_for_each_other(sessions: Sessions, committed_user: User):
    lecture = await _committed_lecture(sessions, committed_user)

    async def save() -> None:
        async with sessions() as db:
            locked = await lock_for_edit(db, lecture.id, content_version=1)
            await asyncio.sleep(0.05)
            locked.content_version += 1
            await db.commit()

    results = await asyncio.gather(save(), save(), return_exceptions=True)

    [error] = [r for r in results if r is not None]
    assert isinstance(error, HTTPException) and error.detail["code"] == "version_conflict"


@pytest.mark.parametrize("kind", [RunKind.OUTLINE, RunKind.SLIDES])
async def test_content_is_locked_while_ai_writes(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    kind: RunKind,
):
    lecture = await _create(client, user_headers)
    db_session.add(
        LectureJob(user_id=normal_user.id, lecture_id=uuid.UUID(lecture["id"]), kind=kind)
    )
    await db_session.commit()

    for response in (
        await _put(client, user_headers, lecture),
        await _patch(client, user_headers, lecture, title="Mới"),
    ):
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "content_locked"


# --- Hậu kiểm và mock ---------------------------------------------------------------------------


def _chapter(**fields: Any) -> ChapterBlueprint:
    return ChapterBlueprint(chapter_index=1, learning_goal="", **{"chapter_title": "A"} | fields)


def test_sanitize_outline_does_not_trust_the_model():
    chapters = [
        _chapter(
            chapter_title="x" * 300,
            activity="chơi",
            minutes=10,
            slide_count=40,
            objectives=["Nêu được A", "Tự bịa"],
            source_section_ids=["[sec_01]", "sec_09", "sec_01"],
        ),
        _chapter(activity="practice", minutes=10, slide_count=0),
        _chapter(minutes=20, slide_count=40),
    ]
    rules = {"valid_codes": {"sec_01"}, "objectives": ["Nêu được A"], "duration_minutes": 45}
    sections = sanitize_outline(chapters, **rules)

    first = sections[0]
    assert (len(first.title), first.activity) == (200, "knowledge")
    assert (first.objectives, first.source_section_ids) == (["Nêu được A"], ["sec_01"])
    assert sum(s.minutes for s in sections) == 45
    # Giáo viên không đặt số slide thì bỏ số AI tự ghi.
    assert [s.slide_count for s in sections] == [None] * 3

    pinned = sanitize_outline(chapters, **rules, target_slide_count=30)
    assert sum(s.slide_count or 0 for s in pinned) == 30
    fewer = sanitize_outline(chapters, **rules, target_slide_count=1)
    assert [s.slide_count for s in fewer] == [1, 1, 1]


@pytest.mark.parametrize("target", [None, 11])
async def test_mock_outline_uses_lesson_structure_and_real_sections(
    db_session: AsyncSession, normal_user: User, target: int | None
):
    material = await _material(db_session, normal_user, pages=9, read=(5, 6, 7))
    lecture = Lecture(
        user_id=normal_user.id,
        material_id=material.id,
        title="Quang hợp",
        duration_minutes=45,
        objectives=["Nêu được A"],
        subject_pack="stem_math_physics",
        language="vi",
        source_page_start=6,
        source_page_end=7,
        render_options={"slide": {"target_slide_count": target}},
    )

    async def ignore(event: str, data: dict) -> None:
        pass

    sections, trace = await LectureComposer().propose_outline(
        db=db_session, lecture=lecture, on_event=ignore
    )

    assert [s.activity for s in sections] == ["opening", "knowledge", "practice", "application"]
    assert sum(s.minutes for s in sections) == 45
    assert sum(s.slide_count or 0 for s in sections) == (target or 0)
    assert all((s.slide_count is None) == (target is None) for s in sections)
    assert {c for s in sections for c in s.source_section_ids} == {"sec_06", "sec_07"}
    assert [o for s in sections for o in s.objectives] == ["Nêu được A"]
    assert trace


# --- Lần chạy -----------------------------------------------------------------------------------


async def _committed_lecture(sessions: Sessions, user: User, **fields: Any) -> Lecture:
    async with sessions() as db:
        material = await _material(db, user)
        lecture = Lecture(
            user_id=user.id, material_id=material.id, **{"title": "Quang hợp"} | fields
        )
        db.add(lecture)
        await db.commit()
    return lecture


async def _start(sessions: Sessions, lecture: Lecture) -> LectureJob:
    async with sessions() as db:
        return await runs.start_run(db, lecture_id=lecture.id, kind=RunKind.OUTLINE)


async def _reload(sessions: Sessions, lecture: Lecture) -> tuple[Lecture, LectureJob, int]:
    async with sessions() as db:
        job = await db.scalar(select(LectureJob).where(LectureJob.lecture_id == lecture.id))
        balance = await db.scalar(select(User.credit_balance).where(User.id == lecture.user_id))
        return await db.get_one(Lecture, lecture.id), job, balance


async def test_outline_endpoint_charges_only_over_quota(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    events: Events,
    monkeypatch: pytest.MonkeyPatch,
):
    material = await _material(db_session, normal_user)
    monkeypatch.setattr(settings, "DAILY_FREE_OUTLINE_RUNS", 0)
    lecture = await _create(client, user_headers, material_id=str(material.id))

    response = await client.post(f"{LECTURES}/{lecture['id']}/outline", headers=user_headers)

    assert response.status_code == 202, response.text
    job = response.json()["job"]
    assert (job["kind"], job["status"], job["credit_cost"]) == ("outline", "queued", 1)
    assert events.jobs == ["run_outline"]
    charged = await db_session.scalar(
        select(CreditTransaction.amount).where(CreditTransaction.user_id == normal_user.id)
    )
    assert charged == -1


async def test_outline_is_refused_when_another_tab_used_the_last_free_run(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    events: Events,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_OUTLINE_RUNS", 1)
    material = await _material(db_session, normal_user)
    first, second = [
        await _create(client, user_headers, material_id=str(material.id)) for _ in range(2)
    ]

    async def propose(lecture: dict, expected_cost: int) -> httpx.Response:
        url = f"{LECTURES}/{lecture['id']}/outline"
        return await client.post(url, headers=user_headers, json={"expected_cost": expected_cost})

    assert (await propose(first, 0)).status_code == 202
    refused = await propose(second, 0)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "cost_changed")
    assert events.jobs == ["run_outline"]
    charges = select(CreditTransaction.amount).where(CreditTransaction.user_id == normal_user.id)
    assert (await db_session.scalars(charges)).all() == []

    assert (await propose(second, 1)).json()["job"]["credit_cost"] == 1


@pytest.mark.parametrize(
    ("read", "pages", "message"),
    [
        ((1, 2), (84, 88), "Chưa đọc trang 84–88"),
        ((84, 85, 87), (84, 89), "Chưa đọc trang 86, 88–89 của"),
        ((), (None, None), "chưa được đọc trang nào"),
    ],
)
@pytest.mark.parametrize("quick", [False, True])
async def test_outline_needs_read_pages(
    db_session: AsyncSession,
    normal_user: User,
    events: Events,
    read: tuple,
    pages: tuple,
    message: str,
    quick: bool,
):
    material = await _material(db_session, normal_user, pages=150, read=read)
    lecture = Lecture(
        user_id=normal_user.id,
        material_id=material.id,
        title="A",
        source_page_start=pages[0],
        source_page_end=pages[1],
    )
    db_session.add(lecture)
    await db_session.commit()

    with pytest.raises(HTTPException) as error:
        await runs.start_run(
            db_session,
            lecture_id=lecture.id,
            kind=RunKind.SLIDES if quick else RunKind.OUTLINE,
            run_input={"propose_outline": quick},
        )

    assert error.value.detail["code"] == "not_ready"
    assert message in error.value.detail["message"]
    assert events.jobs == []


@pytest.mark.parametrize("case", ["blank_page", "before_pages_read"])
async def test_outline_accepts_fully_read_range(
    db_session: AsyncSession, normal_user: User, events: Events, case: str
):
    """Trang trắng không có mục nào nhưng đã đọc; tài liệu cũ có mục mà pages_read rỗng."""
    material = await _material(db_session, normal_user, pages=3, read=(1, 3))
    if case == "blank_page":
        material.pages_read = [{"page_start": 1, "page_end": 3}]
    else:
        material.pages_read = []
        for section in material.sections:
            section.page_start = section.page_end = None
    lecture = Lecture(
        user_id=normal_user.id,
        material_id=material.id,
        title="A",
        source_page_start=1,
        source_page_end=3,
    )
    db_session.add(lecture)
    await db_session.commit()

    await runs.start_run(db_session, lecture_id=lecture.id, kind=RunKind.OUTLINE)

    assert events.jobs == ["run_outline"]


async def test_run_writes_outline(sessions: Sessions, committed_user: User, events: Events):
    lecture = await _committed_lecture(sessions, committed_user)
    job = await _start(sessions, lecture)

    assert await outline_worker.run_outline({}, str(job.id)) == "completed"

    saved, run, _ = await _reload(sessions, lecture)
    assert (saved.status, saved.content_version) == (LectureStatus.OUTLINE_READY, 2)
    assert saved.outline_json and saved.outline_source_hash
    assert (run.status, run.progress) == (LectureJobStatus.COMPLETED, 100)
    assert run.agent_trace
    assert {"progress", "plan_chunk", "agent_event"} <= set(events.names())
    assert events.names()[-1] == "completed"
    assert all(data["job_id"] == str(job.id) for _, data in events.sent)
    # ARQ chạy lại job đã xong thì bỏ qua.
    assert await outline_worker.run_outline({}, str(job.id)) == "skipped"


async def test_proposing_again_keeps_slides_and_status(
    sessions: Sessions, committed_user: User, events: Events
):
    lecture = await _committed_lecture(
        sessions, committed_user, status=LectureStatus.SLIDES_READY, deck_json=DECK
    )
    job = await _start(sessions, lecture)

    await outline_worker.run_outline({}, str(job.id))

    saved, _, _ = await _reload(sessions, lecture)
    assert (saved.status, saved.deck_json) == (LectureStatus.SLIDES_READY, DECK)


async def test_redis_failure_does_not_fail_the_run(
    sessions: Sessions, committed_user: User, events: Events, monkeypatch: pytest.MonkeyPatch
):
    lecture = await _committed_lecture(sessions, committed_user)
    job = await _start(sessions, lecture)

    async def broken(*args: Any) -> None:
        raise ConnectionError("Redis is down")

    monkeypatch.setattr(common, "publish_lecture_event", broken)

    assert await outline_worker.run_outline({}, str(job.id)) == "completed"


async def test_failed_run_keeps_old_outline_and_refunds(
    sessions: Sessions, committed_user: User, events: Events, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "DAILY_FREE_OUTLINE_RUNS", 0)
    old = [_section(title="Cũ")]
    lecture = await _committed_lecture(
        sessions,
        committed_user,
        status=LectureStatus.OUTLINE_READY,
        outline_json=old,
        outline_source_hash="cu",
    )
    job = await _start(sessions, lecture)

    async def broken(self: LectureComposer, **kwargs: Any) -> None:
        await kwargs["on_event"]("plan_chunk", {"delta": "nửa chừng"})
        raise RuntimeError("LLM hỏng")

    monkeypatch.setattr(LectureComposer, "_plan_curriculum", broken)
    with pytest.raises(RuntimeError):
        await outline_worker.run_outline({}, str(job.id))

    saved, run, balance = await _reload(sessions, lecture)
    assert (saved.outline_json, saved.outline_source_hash, saved.content_version) == (old, "cu", 1)
    assert (run.status, balance) == (LectureJobStatus.FAILED, 30)


async def test_refunded_run_writes_nothing(
    sessions: Sessions, committed_user: User, events: Events, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "DAILY_FREE_OUTLINE_RUNS", 0)
    lecture = await _committed_lecture(sessions, committed_user)
    job = await _start(sessions, lecture)
    plan = LectureComposer._plan_curriculum

    async def reaped_meanwhile(self: LectureComposer, **kwargs: Any):
        async with sessions() as db:
            await runs.refund_failed_run(db, job_id=job.id, reason="Treo")
        return await plan(self, **kwargs)

    monkeypatch.setattr(LectureComposer, "_plan_curriculum", reaped_meanwhile)

    assert await outline_worker.run_outline({}, str(job.id)) == "skipped"

    saved, run, balance = await _reload(sessions, lecture)
    assert (saved.outline_json, saved.status) == (None, LectureStatus.DRAFT)
    assert (run.status, balance) == (LectureJobStatus.FAILED, 30)
    assert "completed" not in events.names()


async def test_progress_does_not_revive_a_refunded_run(
    sessions: Sessions, committed_user: User, events: Events
):
    job = await _start(sessions, await _committed_lecture(sessions, committed_user))
    async with sessions() as db:
        stale = await db.get_one(LectureJob, job.id)
        async with sessions() as other:
            await runs.refund_failed_run(other, job_id=job.id, reason="Treo")
        with pytest.raises(common.RunStopped):
            await common.update_progress(db, stale, LectureJobStatus.PLANNING, 30, "...")

    async with sessions() as db:
        assert (await db.get_one(LectureJob, job.id)).status == LectureJobStatus.FAILED
    assert "progress" not in events.names()


# --- SSE ----------------------------------------------------------------------------------------


@pytest.fixture
def channel() -> list[dict]:
    """Các sự kiện mà kênh Redis giả sẽ phát sau một nhịp im lặng."""
    return []


@pytest.fixture
def stream(
    monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession, channel: list[dict]
) -> list[str]:
    """Giả kênh Redis và phiên đọc snapshot, ghi lại thứ tự các bước."""
    steps: list[str] = []

    @asynccontextmanager
    async def subscription(lecture_id: str):
        async def listen():
            yield None
            for event in channel:
                yield event

        steps.append("subscribe")
        try:
            yield listen()
        finally:
            steps.append("unsubscribe")

    @asynccontextmanager
    async def snapshot_session():
        steps.append("read")
        yield db_session
        steps.append("read done")

    close = db_session.close

    async def closing() -> None:
        steps.append("request session closed")
        await close()

    monkeypatch.setattr(db_session, "close", closing)
    monkeypatch.setattr(routes_lecture, "lecture_subscription", subscription)
    monkeypatch.setattr(routes_lecture, "AsyncSessionLocal", snapshot_session)
    return steps


@pytest.mark.parametrize("running", [False, True])
async def test_stream(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    stream: list[str],
    channel: list[dict],
    running: bool,
):
    lecture = await _create(client, user_headers)
    job_id = uuid.uuid4()
    # Lần chạy đã dừng trước đó phát muộn vào cùng kênh: không được lọt ra hay đóng luồng.
    for name in ("progress", "cancelled"):
        channel.append({"event": name, "data": {"job_id": str(uuid.uuid4())}})
    channel.append({"event": "completed", "data": {"job_id": str(job_id)}})
    # Đã đóng ở sự kiện kết thúc của đúng lần chạy thì không đọc tiếp.
    channel.append({"event": "progress", "data": {"job_id": str(job_id)}})
    if running:
        db_session.add(
            LectureJob(
                id=job_id,
                user_id=normal_user.id,
                lecture_id=uuid.UUID(lecture["id"]),
                kind=RunKind.OUTLINE,
            )
        )
        await db_session.commit()
        db_session.expunge_all()
    token = user_headers["Authorization"].split()[1]

    response = await client.get(f"{LECTURES}/{lecture['id']}/stream?token={token}")

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    first, *rest = response.text.removesuffix("\n\n").split("\n\n")
    name, data = first.split("\n")
    assert name == "event: snapshot"
    assert json.loads(data.removeprefix("data: "))["id"] == lecture["id"]
    completed = f'event: completed\ndata: {{"job_id": "{job_id}"}}'
    assert rest == ([": ping", completed] if running else [])
    # Đang chạy thì nhịp ping đọc DB thêm một lần; các sự kiện lạ tới dồn dập ngay sau đó thì không.
    reads = ["read", "read done"] * (2 if running else 1)
    assert stream == ["request session closed", "subscribe", *reads, "unsubscribe"]


class FakePubSub:
    def __init__(self, messages: list[str]) -> None:
        self.messages = messages
        self.calls: list[str] = []

    async def subscribe(self, channel: str) -> None:
        self.calls.append("subscribe")

    async def get_message(self, *, timeout: float, ignore_subscribe_messages: bool = False):
        if not ignore_subscribe_messages:
            self.calls.append("confirmed")
            return {"type": "subscribe"}
        if not self.messages:
            await asyncio.Event().wait()
        raw = self.messages.pop(0)
        return {"data": raw} if raw else None

    async def aclose(self) -> None:
        await asyncio.sleep(0)
        self.calls.append("closed")


@pytest.fixture
def pubsub(monkeypatch: pytest.MonkeyPatch) -> FakePubSub:
    fake = FakePubSub(["", "hỏng", '{"event": "failed"}', '{"event": "progress"}'])
    client = type("Client", (), {"pubsub": lambda self: fake})()
    monkeypatch.setattr(core_redis, "get_redis", lambda: client)
    return fake


async def test_subscription_keeps_listening_after_a_run_ends(pubsub: FakePubSub):
    async with core_redis.lecture_subscription("x") as events:
        assert pubsub.calls == ["subscribe", "confirmed"]
        # Kênh chung cho mọi lần chạy của bài: "failed" không kết thúc việc nghe.
        received = [await anext(events) for _ in range(3)]

    assert received == [None, {"event": "failed"}, {"event": "progress"}]
    assert pubsub.calls[-1] == "closed"


async def test_subscription_closes_when_browser_disconnects(pubsub: FakePubSub):
    pubsub.messages.clear()

    async def listen() -> None:
        async with core_redis.lecture_subscription("x") as events:
            async for _ in events:
                pass

    # Starlette hủy bằng cancel scope của anyio: mọi await sau đó đều bị hủy tiếp nếu không che.
    async with anyio.create_task_group() as group:
        group.start_soon(listen)
        await asyncio.sleep(0.01)
        group.cancel_scope.cancel()

    assert pubsub.calls[-1] == "closed"
