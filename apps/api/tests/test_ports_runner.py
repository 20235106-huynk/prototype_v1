"""Gói môn lỗi, chậm hay sửa bậy thì core vẫn chạy như không có gói."""

import asyncio
import time

import pytest

from app.media.slide_spec import SlideSpec
from app.ports import (
    Chapter,
    Issue,
    PackContext,
    PromptAddition,
    SourceText,
    SubjectHooks,
    SubjectModule,
    runner,
)
from app.ports.registry import use_modules
from tests.test_ports import manifest

CTX = PackContext(title="Bài thử")
CHAPTER = Chapter(index=1, title="Phần 1", activity="knowledge", minutes=10)
SOURCE = SourceText("Nguyên văn", ("sec_01",))


def slide() -> SlideSpec:
    return SlideSpec(slide_number=1, title="Slide thử", bullets=["Ý một"])


async def _issues(hooks: SubjectHooks, slides: list[SlideSpec]) -> list[Issue]:
    with use_modules(SubjectModule(manifest("demo"), hooks=hooks)):
        return await runner.run_port("demo", "after_chapter", CTX, CHAPTER, slides, SOURCE)


async def test_result_of_the_pack_comes_back():
    class Hooks(SubjectHooks):
        def after_chapter(self, ctx, chapter, slides, source):
            return [Issue(f"{ctx.title} {chapter.index} {source.section_ids[0]}", index=0)]

    assert await _issues(Hooks(), [slide()]) == [Issue("Bài thử 1 sec_01", index=0)]


async def test_lecture_without_an_installed_pack_gets_the_default():
    with use_modules():
        assert await runner.run_port("general", "before_outline", CTX, "") == PromptAddition()
        assert await runner.run_port("general", "after_deck", CTX, None) == []


async def test_error_in_the_pack_is_ignored():
    class Hooks(SubjectHooks):
        def after_chapter(self, ctx, chapter, slides, source):
            raise RuntimeError("hỏng")

    assert await _issues(Hooks(), [slide()]) == []


@pytest.mark.parametrize("wrong", [None, "chữ", [1], PromptAddition("x")])
async def test_wrong_result_is_ignored(wrong):
    class Hooks(SubjectHooks):
        def after_chapter(self, ctx, chapter, slides, source):
            return wrong

    assert await _issues(Hooks(), [slide()]) == []


async def test_slow_pack_is_ignored(monkeypatch: pytest.MonkeyPatch):
    class Hooks(SubjectHooks):
        def after_chapter(self, ctx, chapter, slides, source):
            time.sleep(0.5)
            return [Issue("muộn")]

    monkeypatch.setattr(runner, "PORT_TIMEOUT_SEC", 0.05)
    started = time.monotonic()
    assert await _issues(Hooks(), [slide()]) == []
    assert time.monotonic() - started < 0.4


async def test_pack_cannot_change_the_slides():
    class Hooks(SubjectHooks):
        def after_chapter(self, ctx, chapter, slides, source):
            slides[0].title = "Đã đổi"
            slides[0].bullets.clear()
            return []

    original = slide()
    await _issues(Hooks(), [original])
    assert original.title == "Slide thử" and original.bullets == ["Ý một"]


async def test_cancelling_the_run_still_works():
    class Hooks(SubjectHooks):
        def after_chapter(self, ctx, chapter, slides, source):
            time.sleep(0.3)
            return []

    task = asyncio.create_task(_issues(Hooks(), [slide()]))
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
