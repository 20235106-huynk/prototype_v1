"""Dữ liệu cho màn hình Duyệt dàn ý và tiến độ (PR-FE-11)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.lectures.lecture_view import to_lecture_detail
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, RunKind
from app.domains.lectures.run_duration import MIN_SAMPLES, RECENT_SAMPLES, typical_run_seconds
from app.domains.materials.models import LearningMaterial, MaterialSection


async def _lecture(db: AsyncSession, user: User, **fields) -> Lecture:
    lecture = Lecture(user_id=user.id, title="Quang hợp", jobs=[], **fields)
    db.add(lecture)
    await db.flush()
    return lecture


async def _runs(
    db: AsyncSession,
    lecture: Lecture,
    seconds: list[int],
    *,
    status: LectureJobStatus = LectureJobStatus.COMPLETED,
    kind: RunKind = RunKind.NARRATION,
    days_ago: int = 1,
) -> None:
    started = datetime.now(UTC) - timedelta(days=days_ago)
    for duration in seconds:
        db.add(
            LectureJob(
                lecture_id=lecture.id,
                user_id=lecture.user_id,
                kind=kind,
                status=status,
                created_at=started,
                updated_at=started + timedelta(seconds=duration),
            )
        )
    await db.flush()


@pytest.mark.asyncio
async def test_no_estimate_until_enough_completed_runs(
    db_session: AsyncSession, normal_user: User
) -> None:
    lecture = await _lecture(db_session, normal_user)
    await _runs(db_session, lecture, [60] * (MIN_SAMPLES - 1))
    # Lần lỗi, bị dừng và lần loại khác không được tính là mẫu.
    await _runs(db_session, lecture, [60], status=LectureJobStatus.FAILED)
    await _runs(db_session, lecture, [60], status=LectureJobStatus.CANCELLED)
    await _runs(db_session, lecture, [60], kind=RunKind.IMAGE)

    assert await typical_run_seconds(db_session, RunKind.NARRATION) is None


@pytest.mark.asyncio
async def test_estimate_is_median_of_recent_runs(
    db_session: AsyncSession, normal_user: User
) -> None:
    lecture = await _lecture(db_session, normal_user)
    await _runs(db_session, lecture, [9000] * RECENT_SAMPLES, days_ago=30)
    half = RECENT_SAMPLES // 2
    await _runs(db_session, lecture, [60] * half + [120] * half)

    assert await typical_run_seconds(db_session, RunKind.NARRATION) == 90


@pytest.mark.asyncio
async def test_detail_has_estimate_only_while_running(
    db_session: AsyncSession, normal_user: User
) -> None:
    lecture = await _lecture(db_session, normal_user)
    await _runs(db_session, lecture, [40] * MIN_SAMPLES)
    await db_session.refresh(lecture, ["jobs"])
    assert (await to_lecture_detail(db_session, lecture)).active_run_typical_seconds is None

    await _runs(db_session, lecture, [0], status=LectureJobStatus.QUEUED)
    await db_session.refresh(lecture, ["jobs"])
    assert (await to_lecture_detail(db_session, lecture)).active_run_typical_seconds == 40


@pytest.mark.asyncio
async def test_detail_lists_source_sections_with_pages(
    db_session: AsyncSession, normal_user: User
) -> None:
    material = LearningMaterial(
        user_id=normal_user.id,
        filename="bai.pdf",
        content_type="application/pdf",
        file_size=1,
        storage_key="x",
        page_count=3,
        sections=[
            MaterialSection(
                section_code=f"sec_{n:02d}",
                section_index=n,
                heading=f"Mục {n}",
                page_start=n,
                page_end=n,
                content="Nội dung",
            )
            for n in (1, 2, 3)
        ],
    )
    db_session.add(material)
    await db_session.flush()
    lecture = await _lecture(
        db_session,
        normal_user,
        material_id=material.id,
        source_page_start=2,
        source_page_end=3,
    )

    detail = await to_lecture_detail(db_session, lecture)

    assert [(s.section_code, s.page_start) for s in detail.source_sections] == [
        ("sec_02", 2),
        ("sec_03", 3),
    ]
