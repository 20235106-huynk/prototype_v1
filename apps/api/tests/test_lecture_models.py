"""Bài giảng tách khỏi từng lần chạy AI (PR-FLOW-01)."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)


@pytest.fixture
async def lecture(db_session: AsyncSession) -> Lecture:
    user = User(email=f"{uuid.uuid4()}@example.com", hashed_password="not-a-real-hash")
    lecture = Lecture(user=user, title="Quang hợp", status=LectureStatus.OUTLINE_READY)
    db_session.add_all([user, lecture])
    await db_session.commit()
    return lecture


def _run(lecture: Lecture, status: LectureJobStatus = LectureJobStatus.QUEUED) -> LectureJob:
    return LectureJob(
        lecture_id=lecture.id, user_id=lecture.user_id, kind=RunKind.SLIDES, status=status
    )


async def test_second_active_run_is_rejected(db_session: AsyncSession, lecture: Lecture):
    db_session.add(_run(lecture, LectureJobStatus.GENERATING_DECK))
    await db_session.commit()

    db_session.add(_run(lecture))
    with pytest.raises(IntegrityError, match="uq_lecture_jobs_active_run"):
        await db_session.commit()


@pytest.mark.parametrize(
    "finished",
    [LectureJobStatus.COMPLETED, LectureJobStatus.FAILED, LectureJobStatus.CANCELLED],
)
async def test_can_run_again_after_previous_run_ends(
    db_session: AsyncSession, lecture: Lecture, finished: LectureJobStatus
):
    db_session.add_all([_run(lecture, finished), _run(lecture, finished)])
    await db_session.commit()

    db_session.add(_run(lecture))
    await db_session.commit()


async def test_different_lectures_can_run_together(db_session: AsyncSession, lecture: Lecture):
    other = Lecture(user_id=lecture.user_id, title="Hô hấp tế bào")
    db_session.add(other)
    await db_session.commit()

    db_session.add_all([_run(lecture), _run(other)])
    await db_session.commit()


async def test_failed_run_keeps_lecture_status(db_session: AsyncSession, lecture: Lecture):
    # TODO(PR-FLOW-02): Thử lại bằng luồng xử lý lỗi thật (refund_failed_run).
    run = _run(lecture)
    db_session.add(run)
    await db_session.commit()

    run.status = LectureJobStatus.FAILED
    run.error_message = "LLM timeout"
    await db_session.commit()

    status = await db_session.scalar(select(Lecture.status).where(Lecture.id == lecture.id))
    assert status is LectureStatus.OUTLINE_READY
