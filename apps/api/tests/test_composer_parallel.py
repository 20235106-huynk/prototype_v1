"""Soạn song song nhiều phần của một bài (PR-PIPE-03)."""

import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.lectures.composer import (
    ChapterBlueprint,
    ChapterSlidesDraft,
    LectureComposer,
    SlideDraft,
)
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import OutlineSection
from tests.test_source_images import _lesson

Drafter = Callable[[ChapterBlueprint], Any]


@pytest.fixture(autouse=True)
def no_review(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENABLE_GROUNDING_VERIFIER", False)
    monkeypatch.setattr(settings, "AGENT_CHAPTER_BATCH_SIZE", 3)


def _draft_with(monkeypatch: pytest.MonkeyPatch, before_reply: Drafter, **fields: Any) -> None:
    """Mỗi phần chờ `before_reply` rồi trả 2 slide có tên theo số phần."""

    async def draft(self: LectureComposer, *, chapter: ChapterBlueprint, **_: Any) -> Any:
        await before_reply(chapter)
        return ChapterSlidesDraft(
            slides=[SlideDraft(title=f"{chapter.chapter_index}.{n}", **fields) for n in (1, 2)]
        )

    monkeypatch.setattr(LectureComposer, "_draft_chapter_slides", draft)


async def _write(
    db: AsyncSession, lecture: Lecture, sections: int, on_section_done: Any = None
) -> Any:
    async def ignore(event: str, data: dict) -> None:
        pass

    outline = [
        OutlineSection(title=f"Phần {n}", minutes=10, slide_count=2, source_section_ids=["sec_01"])
        for n in range(1, sections + 1)
    ]
    # Chờ nhau mà không song song thì báo lỗi thay vì treo.
    async with asyncio.timeout(5):
        return await LectureComposer().write_slides(
            db=db,
            lecture=lecture,
            outline=outline,
            on_event=ignore,
            on_section_done=on_section_done,
        )


async def test_slow_first_section_keeps_outline_order(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    lecture, _ = await _lesson(db_session, normal_user)
    second_done = asyncio.Event()

    async def first_waits_for_second(chapter: ChapterBlueprint) -> None:
        if chapter.chapter_index == 1:
            await second_done.wait()

    progress: list[tuple[int, int]] = []

    async def section_done(done: int, total: int) -> None:
        progress.append((done, total))
        second_done.set()

    _draft_with(monkeypatch, first_waits_for_second)

    deck, trace = await _write(db_session, lecture, 2, section_done)

    assert [s.title for s in deck.slides] == ["1.1", "1.2", "2.1", "2.2"]
    assert [s.slide_number for s in deck.slides] == [1, 2, 3, 4]
    assert progress == [(1, 2), (2, 2)]
    assert ["phần 1" in trace[0]["detail"], "phần 2" in trace[-1]["detail"]] == [True, True]


async def test_batch_size_limits_sections_and_callbacks_never_overlap(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "AGENT_CHAPTER_BATCH_SIZE", 2)
    lecture, _ = await _lesson(db_session, normal_user)
    running = {"draft": 0, "callback": 0}
    peak = {"draft": 0, "callback": 0}

    async def occupy(kind: str) -> None:
        running[kind] += 1
        peak[kind] = max(peak[kind], running[kind])
        await asyncio.sleep(0.01)
        running[kind] -= 1

    _draft_with(monkeypatch, lambda chapter: occupy("draft"))

    async def section_done(done: int, total: int) -> None:
        await occupy("callback")

    await _write(db_session, lecture, 5, section_done)

    assert peak == {"draft": 2, "callback": 1}


@pytest.mark.parametrize("failing", ["section", "callback"])
async def test_failure_cancels_the_other_sections(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch, failing: str
):
    lecture, _ = await _lesson(db_session, normal_user)
    waiting = asyncio.Event()
    cancelled: list[int] = []

    async def reply(chapter: ChapterBlueprint) -> None:
        if chapter.chapter_index == 2:
            await waiting.wait()
            if failing == "section":
                raise RuntimeError("hỏng")
            return
        try:
            waiting.set()
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.append(chapter.chapter_index)
            raise

    async def section_done(done: int, total: int) -> None:
        raise RuntimeError("hỏng")

    _draft_with(monkeypatch, reply)

    with pytest.raises(RuntimeError, match="hỏng"):
        await _write(db_session, lecture, 2, section_done)

    assert cancelled == [1]


async def test_sections_drafted_together_do_not_share_a_picture(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    lecture, _ = await _lesson(db_session, normal_user)
    both = asyncio.Barrier(2)

    async def together(chapter: ChapterBlueprint) -> None:
        await both.wait()

    wanted = {"material_image": "img_1", "image_prompt": "p", "image_hint": "h"}
    _draft_with(monkeypatch, together, layout="image_split", **wanted)

    deck, _ = await _write(db_session, lecture, 2)

    with_picture = [s for s in deck.slides if s.image_key]
    assert len(with_picture) == 1
    for slide in deck.slides:
        if slide is not with_picture[0]:
            assert (slide.image_prompt, slide.image_hint, slide.image_source) == ("p", "h", None)
