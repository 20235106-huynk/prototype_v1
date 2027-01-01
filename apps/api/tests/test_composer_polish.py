"""Đọc lại cả bài sau khi soạn xong và tinh chỉnh."""

from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.lectures.composer import (
    ChapterBlueprint,
    ChapterDraft,
    DeckEdit,
    LectureComposer,
    SectionSource,
    SlideDraft,
    apply_edits,
)
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import OutlineSection
from tests.test_figure_flow import APPROVED
from tests.test_figure_flow import Model as SectionModel
from tests.test_outline_flow import _material

REJECTED = {"approved": False, "score": 5, "grounding_ok": False, "issues": ["Bịa số liệu"]}


class Model(SectionModel):
    """LLM giả: soạn lần lượt từng phần rồi đọc lại cả bài."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *replies: Any) -> None:
        super().__init__(monkeypatch, *replies)
        monkeypatch.setattr(settings, "AGENT_DECK_POLISH_LOOPS", 2)
        monkeypatch.setattr(settings, "AGENT_CHAPTER_BATCH_SIZE", 1)


def _section(*titles: str) -> dict:
    return {"slides": [{"title": t, "bullets": [f"ý {t}"]} for t in titles], "done": True}


def _edit(action: str, number: int, **slide: Any) -> dict:
    return {"action": action, "slide_number": number, "reason": "trùng ý", "slide": slide}


async def _write(db: AsyncSession, user: User, sections: int = 2) -> tuple[list[Any], list[dict]]:
    material = await _material(db, user)
    lecture = Lecture(
        user_id=user.id,
        material_id=material.id,
        title="Bài",
        language="vi",
        subject_pack="general",
        objectives=[],
    )

    async def ignore(event: str, data: dict) -> None:
        pass

    deck, trace = await LectureComposer().write_slides(
        db=db,
        lecture=lecture,
        outline=[
            OutlineSection(title=f"Phần {n}", minutes=20, source_section_ids=["sec_01"])
            for n in range(1, sections + 1)
        ],
        on_event=ignore,
    )
    return deck.slides, trace


async def test_whole_deck_is_reread_and_changed_sections_are_checked_again(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    model = Model(
        monkeypatch,
        *(_section("A", "B"), APPROVED),
        *(_section("B lặp", "C"), APPROVED),
        {"edits": [_edit("delete", 3), _edit("replace", 4, title="C rõ hơn")]},
        APPROVED,  # chỉ phần 2 bị sửa nên chỉ đối chiếu lại phần 2
        {"edits": []},
    )

    slides, trace = await _write(db_session, normal_user)

    assert [(s.slide_number, s.title) for s in slides] == [(1, "A"), (2, "B"), (3, "C rõ hơn")]
    assert slides[2].bullets == ["ý C"]  # trường không nhắc tới thì giữ
    assert model.replies == []
    deck_prompt = model.calls[4][1]
    assert "## Phần 2" in deck_prompt and '3. {"title":"B lặp"' in deck_prompt
    assert "trùng ý" in model.calls[5][1] and "không tính là thiếu" in model.calls[5][1]
    assert [e["action"] for e in trace if e["agent"] == "DeckEditor"] == [
        "read_deck",
        "polish_kept",
        "read_deck",
    ]


async def test_edit_that_breaks_grounding_is_dropped(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    model = Model(
        monkeypatch,
        *(_section("A"), APPROVED),
        {"edits": [_edit("replace", 1, title="A bịa")]},
        REJECTED,
    )

    slides, trace = await _write(db_session, normal_user, sections=1)

    assert [(s.title, s.grounding_status) for s in slides] == [("A", "grounded")]
    assert trace[-1]["action"] == "polish_dropped"
    assert model.replies == []  # không nhận được gì thì không đọc lại nữa


@pytest.mark.parametrize(
    ("replies", "failed"),
    [
        ([RuntimeError("LLM lỗi")], True),
        ([{"sai": 1}, {}], True),
        ([{"edits": None}, ["lạ"]], True),
        ([{"edits": [{"action": "?"}, 3]}], False),
    ],
)
async def test_failed_reread_keeps_the_deck(
    db_session: AsyncSession,
    normal_user: User,
    monkeypatch: pytest.MonkeyPatch,
    replies: list[Any],
    failed: bool,
):
    model = Model(monkeypatch, _section("A"), APPROVED, *replies)

    slides, trace = await _write(db_session, normal_user, sections=1)

    assert [(s.title, s.grounding_status) for s in slides] == [("A", "grounded")]
    assert model.replies == []
    assert (trace[-1]["action"] == "read_deck_failed") is failed


async def test_a_malformed_reread_is_asked_once_more(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    model = Model(
        monkeypatch,
        *(_section("A"), APPROVED),
        {"sai": 1},
        {"edits": [_edit("replace", 1, title="A rõ hơn")]},
        APPROVED,
        {"edits": []},
    )

    slides, trace = await _write(db_session, normal_user, sections=1)

    assert [s.title for s in slides] == ["A rõ hơn"]
    assert "edits" in model.calls[3][-1]  # lượt hỏi lại có nhắc đúng mẫu
    assert "read_deck_failed" not in [step["action"] for step in trace]
    assert model.replies == []


async def test_polish_can_fix_what_the_section_loop_left(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    model = Model(
        monkeypatch,
        *(_section("A"), REJECTED),
        {"edits": [_edit("replace", 1, title="A đúng")]},
        APPROVED,
        {"edits": []},
    )

    slides, _ = await _write(db_session, normal_user, sections=1)

    assert "Vấn đề còn lại: Bịa số liệu" in model.calls[2][1]
    assert (slides[0].title, slides[0].grounding_status) == ("A đúng", "grounded")


def _apply(*edits: dict, count: int | None = None, room: int = 5) -> list[str]:
    draft = ChapterDraft(
        chapter=ChapterBlueprint(
            chapter_index=1, chapter_title="P", learning_goal="", slide_count=count
        ),
        source=SectionSource("", {}),
        room=room,
        slides=[SlideDraft(title=t, material_image=f"img_{t}") for t in "ab"],
        issues=[],
        rank=(True, True, 0, 9.0),
        trace=[],
    )
    slides = apply_edits(draft, [DeckEdit.model_validate(e) for e in edits], first_number=4)
    return [f"{s.title}:{s.material_image or ''}" for s in slides]


def test_apply_edits():
    kept = ["a:img_a", "b:img_b"]
    new = _edit("insert_after", 4, title="mới", material_image="img_9")

    assert _apply(new) == ["a:img_a", "mới:", "b:img_b"]
    assert _apply(new, room=2) == kept
    assert _apply(new, _edit("delete", 4), room=2) == kept[1:]
    assert _apply(_edit("delete", 4), new, room=2) == ["mới:", "b:img_b"]
    # Không đổi hình đã chọn, không để phần trống, bỏ qua sửa sai.
    assert _apply(_edit("replace", 5, title="B", material_image="x")) == ["a:img_a", "B:img_b"]
    assert _apply(_edit("delete", 4), _edit("delete", 5)) == ["b:img_b"]
    assert _apply(_edit("replace", 4, title=""), _edit("replace", 9, title="x")) == kept
    # Giáo viên đã đặt số slide: chỉ được sửa.
    assert _apply(new, _edit("delete", 4), _edit("replace", 5, title="B"), count=2) == [
        "a:img_a",
        "B:img_b",
    ]
    assert _apply({"action": "insert_after", "slide_number": 3, "slide": {"title": "đầu"}})[0] == (
        "đầu:"
    )
