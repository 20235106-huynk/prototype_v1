"""Bảy cổng quy trình của gói môn trong LectureComposer."""

import json
import logging
from types import SimpleNamespace
from typing import Any

import pytest
from openai.resources.chat.completions import AsyncCompletions
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.lectures.composer import (
    ChapterBlueprint,
    ChapterDraft,
    LectureComposer,
    SectionSource,
    SlideDraft,
)
from app.domains.lectures.models import Lecture
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS
from app.domains.lectures.schemas import OutlineSection
from app.media.slide_spec import SlideDeckSpec, SlideSpec
from app.ports import (
    Chapter,
    Issue,
    PackContext,
    PromptAddition,
    SourceText,
    SubjectHooks,
    SubjectModule,
)
from app.ports.registry import use_modules
from tests.test_figure_flow import APPROVED, Model
from tests.test_outline_flow import _material
from tests.test_ports import manifest


async def _ignore(event: str, data: dict[str, Any]) -> None:
    pass


def _lecture(user: User, material_id: Any = None, **fields: Any) -> Lecture:
    defaults: dict[str, Any] = {
        "user_id": user.id,
        "material_id": material_id,
        "title": "Bài quang hợp",
        "grade_level": "Lớp 10",
        "duration_minutes": 45,
        "objectives": ["Nêu được khái niệm"],
        "language": "vi",
        "subject_pack": "demo",
        "lesson_type_id": "new_lesson",
        "pack_options": {"show_hint": True, "exercise_count": 3},
        "include_images": False,
    }
    return Lecture(**(defaults | fields))


def _outline_llm(monkeypatch: pytest.MonkeyPatch, blueprint: dict[str, Any]) -> list[tuple[str, ...]]:
    """LLM giả cho propose_outline: lượt đầu stream dàn ý chữ, lượt sau trả JSON."""
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)

    async def create(_: AsyncCompletions, **kwargs: Any) -> Any:
        calls.append(tuple(m["content"] for m in kwargs["messages"]))
        if kwargs.get("stream"):
            async def chunks():
                yield SimpleNamespace(
                    choices=[SimpleNamespace(delta=SimpleNamespace(content="1. Mở đầu [sec_01]"))]
                )

            return chunks()
        message = SimpleNamespace(content=json.dumps(blueprint))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    monkeypatch.setattr(AsyncCompletions, "create", create)
    return calls


BLUEPRINT: dict[str, Any] = {
    "deck_title": "Bài quang hợp",
    "chapters": [
        {
            "chapter_index": 1,
            "chapter_title": "Mở đầu",
            "activity": "opening",
            "learning_goal": "Gợi mở vấn đề",
            "minutes": 15,
            "source_section_ids": ["sec_01"],
        },
        {
            "chapter_index": 2,
            "chapter_title": "Kiến thức mới",
            "activity": "knowledge",
            "learning_goal": "Hiểu khái niệm",
            "objectives": ["Nêu được khái niệm"],
            "minutes": 30,
            "source_section_ids": ["sec_02"],
        },
    ],
}


async def test_outline_ports_run_in_order_and_add_prompt(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    material = await _material(db_session, normal_user)
    lecture = _lecture(normal_user, material.id)
    seen: list[str] = []
    seen_ctx: list[PackContext] = []
    seen_chapters: list[list[Chapter]] = []

    class Hooks(SubjectHooks):
        def before_outline(self, ctx: PackContext, document_map: str) -> PromptAddition:
            seen.append("before_outline")
            seen_ctx.append(ctx)
            assert "sec_01" in document_map
            return PromptAddition(
                text="Chia rõ hoạt động đọc hiểu.",
                warnings=("Tài liệu ngắn, cân nhắc gộp phần.",),
            )

        def after_outline(self, ctx: PackContext, chapters: Any) -> list[Issue]:
            seen.append("after_outline")
            seen_chapters.append(list(chapters))
            return [Issue("Thiếu hoạt động luyện tập", index=1)]

    calls = _outline_llm(monkeypatch, BLUEPRINT)
    with use_modules(SubjectModule(manifest("demo"), hooks=Hooks())):
        sections, trace = await LectureComposer().propose_outline(
            db=db_session, lecture=lecture, on_event=_ignore
        )

    assert seen == ["before_outline", "after_outline"]
    assert len(sections) == 2 and len(seen_chapters[0]) == 2
    assert seen_ctx[0] == PackContext(
        title="Bài quang hợp",
        grade_level="Lớp 10",
        duration_minutes=45,
        objectives=("Nêu được khái niệm",),
        language="vi",
        lesson_type_id="new_lesson",
        options={"show_hint": True, "exercise_count": 3},
    )
    assert "Yêu cầu riêng của môn:\nChia rõ hoạt động đọc hiểu." in calls[0][0]
    assert any(
        entry["action"] == "pack_warning" and "Tài liệu ngắn" in entry["detail"] for entry in trace
    )
    assert any(
        entry["action"] == "pack_issue"
        and entry.get("port") == "after_outline"
        and entry["detail"] == "Thiếu hoạt động luyện tập"
        for entry in trace
    )


async def test_chapter_prompt_runs_once_per_chapter_and_after_chapter_marks_slides(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    material = await _material(db_session, normal_user)
    lecture = _lecture(normal_user, material.id)
    seen: list[str] = []

    class Hooks(SubjectHooks):
        def chapter_prompt(
            self, ctx: PackContext, chapter: Chapter, source: SourceText
        ) -> PromptAddition:
            seen.append("chapter_prompt")
            assert chapter.index == 1 and "sec_01" in source.section_ids
            return PromptAddition(text="Mỗi slide nêu một ý chính.", warnings=("Lưu ý phần 1",))

        def after_chapter(
            self, ctx: PackContext, chapter: Chapter, slides: Any, source: SourceText
        ) -> list[Issue]:
            seen.append("after_chapter")
            return [
                Issue("Thiếu ví dụ cụ thể", index=0),
                Issue("Chỉ số ngoài phạm vi", index=99),
                Issue("Góp ý chung cả phần", index=None),
            ]

        def after_deck(self, ctx: PackContext, deck: SlideDeckSpec) -> list[Issue]:
            seen.append("after_deck")
            assert len(deck.slides) == 2
            return [Issue("Kiểm tra mạch chuyển giữa hai slide")]

    # Phần này cần 2 lượt soạn để kiểm tra chapter_prompt chỉ gọi 1 lần.
    model = Model(
        monkeypatch,
        {"slides": [{"title": "Slide 1"}], "done": False},
        {"slides": [{"title": "Slide 2"}], "done": True},
        APPROVED,
    )
    section = OutlineSection(
        title="Phần 1",
        activity="knowledge",
        minutes=20,
        source_section_ids=["sec_01"],
    )
    with use_modules(SubjectModule(manifest("demo"), hooks=Hooks())):
        deck, trace = await LectureComposer().write_slides(
            db=db_session, lecture=lecture, outline=[section], on_event=_ignore
        )

    assert seen == ["chapter_prompt", "after_chapter", "after_deck"]
    # Cả hai lượt soạn đều nhận cùng đoạn thêm từ chapter_prompt.
    assert "Yêu cầu riêng của môn:\nMỗi slide nêu một ý chính." in model.calls[0][0]
    assert "Yêu cầu riêng của môn:\nMỗi slide nêu một ý chính." in model.calls[1][0]

    assert deck.slides[0].grounding_status == "needs_review"
    assert deck.slides[0].grounding_issues == ["Thiếu ví dụ cụ thể"]
    assert deck.slides[1].grounding_status == "grounded"
    assert deck.slides[1].grounding_issues == []

    logged_issues = [entry["detail"] for entry in trace if entry["action"] == "pack_issue"]
    assert "Chỉ số ngoài phạm vi" in logged_issues
    assert "Góp ý chung cả phần" in logged_issues
    assert "Kiểm tra mạch chuyển giữa hai slide" in logged_issues
    assert any(
        entry["action"] == "pack_warning" and entry["detail"] == "Lưu ý phần 1" for entry in trace
    )


async def test_after_chapter_does_not_touch_manual_slide(monkeypatch: pytest.MonkeyPatch):
    composer = LectureComposer()
    chapter = ChapterBlueprint(
        chapter_index=1,
        chapter_title="Phần 1",
        learning_goal="Hiểu bài",
        minutes=10,
        source_section_ids=["sec_01"],
    )
    draft = ChapterDraft(
        chapter=chapter,
        source=SectionSource(text="Nội dung", citations={"sec_01": "Mục 1"}),
        room=1,
        slides=[SlideDraft(title="Slide giáo viên tự thêm")],
        issues=[],
        rank=(True, True, 0, 9.0),
        trace=[],
    )
    manual_slide = SlideSpec(
        slide_number=1,
        title="Slide giáo viên tự thêm",
        grounding_status="manual",
        grounding_issues=[],
    )
    monkeypatch.setattr(composer, "_to_slide", lambda *_args, **_kwargs: manual_slide)

    class Hooks(SubjectHooks):
        def after_chapter(self, ctx: PackContext, chapter: Chapter, slides: Any, source: SourceText):
            return [Issue("Không được chạm slide manual", index=0)]

    with use_modules(SubjectModule(manifest("demo"), hooks=Hooks())):
        [result] = await composer._finish_chapter(
            draft,
            pack=BUILTIN_SUBJECT_PACKS["general"],
            include_images=False,
            figure_kinds=[],
            used_keys=set(),
            on_event=_ignore,
            pack_id="demo",
            pack_ctx=PackContext(title="Bài thử"),
        )

    assert result.grounding_status == "manual"
    assert result.grounding_issues == []


async def test_rewrite_slide_runs_chapter_prompt_and_after_chapter(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    material = await _material(db_session, normal_user)
    lecture = _lecture(normal_user, material.id)
    seen: list[str] = []

    class Hooks(SubjectHooks):
        def chapter_prompt(
            self, ctx: PackContext, chapter: Chapter, source: SourceText
        ) -> PromptAddition:
            seen.append("chapter_prompt")
            return PromptAddition(text="Giữ ngôn ngữ ngắn gọn.")

        def after_chapter(
            self, ctx: PackContext, chapter: Chapter, slides: Any, source: SourceText
        ) -> list[Issue]:
            seen.append("after_chapter")
            return [Issue("Cần kiểm tra lại thuật ngữ", index=0)]

    model = Model(monkeypatch, {"slides": [{"title": "Slide đã viết lại"}], "done": True}, APPROVED)
    original = SlideSpec(
        slide_number=2,
        title="Slide cũ",
        bullets=["Ý cũ"],
        source_section_ids=["sec_01"],
    )
    with use_modules(SubjectModule(manifest("demo"), hooks=Hooks())):
        rewritten, _ = await LectureComposer().rewrite_slide(
            db=db_session,
            lecture=lecture,
            slide=original,
            previous_title="Slide 1",
            next_title="Slide 3",
            on_event=_ignore,
        )

    assert seen == ["chapter_prompt", "after_chapter"]
    assert "Yêu cầu riêng của môn:\nGiữ ngôn ngữ ngắn gọn." in model.calls[0][0]
    assert rewritten.grounding_status == "needs_review"
    assert "Cần kiểm tra lại thuật ngữ" in rewritten.grounding_issues


async def test_narration_ports_add_prompt_log_issues_and_keep_mock_mode(
    normal_user: User, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    lecture = _lecture(normal_user)
    slide = SlideSpec(slide_number=1, title="Mở đầu", bullets=["Ý một"])
    deck = SlideDeckSpec(deck_title=lecture.title, slides=[slide])
    seen: list[str] = []

    class Hooks(SubjectHooks):
        def narration_prompt(self, ctx: PackContext, slide: SlideSpec) -> PromptAddition:
            seen.append("narration_prompt")
            return PromptAddition(text="Giọng đọc chậm, nhấn từ khóa.")

        def after_narration(self, ctx: PackContext, slide: SlideSpec, script: str) -> list[Issue]:
            seen.append("after_narration")
            assert "Xin chào" in script
            return [Issue("Lời đọc hơi ngắn so với slide")]

    # Nhánh mock không đổi và không gọi cổng.
    monkeypatch.setattr(settings, "LLM_MOCK_MODE", True)
    with use_modules(SubjectModule(manifest("demo"), hooks=Hooks())):
        mock_script = await LectureComposer().write_narration(
            lecture=lecture, deck=deck, slide=slide
        )
    assert mock_script == "Mở đầu. Ý một."
    assert seen == []

    # Nhánh thật gọi đủ narration_prompt và after_narration.
    model = Model(monkeypatch, {"narration": "Xin chào các em, hôm nay ta tìm hiểu ý một."})
    with (
        caplog.at_level(logging.INFO),
        use_modules(SubjectModule(manifest("demo"), hooks=Hooks())),
    ):
        script = await LectureComposer().write_narration(lecture=lecture, deck=deck, slide=slide)

    assert script == "Xin chào các em, hôm nay ta tìm hiểu ý một."
    assert seen == ["narration_prompt", "after_narration"]
    assert "Yêu cầu riêng của môn:\nGiọng đọc chậm, nhấn từ khóa." in model.calls[0][0]
    assert "Lời đọc hơi ngắn so với slide" in caplog.text


async def test_prompts_are_identical_when_no_pack_adds_text(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    material = await _material(db_session, normal_user)
    lecture = _lecture(normal_user, material.id)
    section = OutlineSection(
        title="Phần 1", activity="knowledge", minutes=15, source_section_ids=["sec_01"]
    )
    slide = SlideSpec(slide_number=1, title="Mở đầu", bullets=["Ý một"])
    deck = SlideDeckSpec(deck_title=lecture.title, slides=[slide])

    async def capture_prompts() -> tuple[str, str, str]:
        outline_calls = _outline_llm(monkeypatch, BLUEPRINT)
        await LectureComposer().propose_outline(db=db_session, lecture=lecture, on_event=_ignore)

        slide_model = Model(monkeypatch, {"slides": [{"title": "A"}], "done": True}, APPROVED)
        await LectureComposer().write_slides(
            db=db_session, lecture=lecture, outline=[section], on_event=_ignore
        )

        narration_model = Model(monkeypatch, {"narration": "Lời đọc mẫu rõ ràng."})
        await LectureComposer().write_narration(lecture=lecture, deck=deck, slide=slide)
        return outline_calls[0][0], slide_model.calls[0][0], narration_model.calls[0][0]

    class Silent(SubjectHooks):
        """Gói có viết hàm nhưng không thêm chữ nào."""

        def before_outline(self, ctx: PackContext, document_map: str) -> PromptAddition:
            return PromptAddition("  ")

        def chapter_prompt(
            self, ctx: PackContext, chapter: Chapter, source: SourceText
        ) -> PromptAddition:
            return PromptAddition("")

        def narration_prompt(self, ctx: PackContext, slide: SlideSpec) -> PromptAddition:
            return PromptAddition("")

    # Cùng một bản khai, vì loại tiết và cách dạy trong bản khai tự nó đã đổi lệnh.
    with use_modules(SubjectModule(manifest("demo"))):
        without_hooks = await capture_prompts()

    with use_modules(SubjectModule(manifest("demo"), hooks=Silent())):
        with_silent_hooks = await capture_prompts()

    assert without_hooks == with_silent_hooks
    assert all("Yêu cầu riêng của môn:" not in prompt for prompt in without_hooks)
