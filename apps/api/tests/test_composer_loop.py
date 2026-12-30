"""Xây dần từng phần của bài: viết vài slide, nhìn lại, viết tiếp tới khi đủ."""

import json
from typing import Any

import httpx
import openai
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.lectures.composer import LectureComposer, SlideDraft, place_slides
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import OutlineSection
from app.media.slide_spec import SlideSpec
from tests.test_figure_flow import APPROVED
from tests.test_figure_flow import Model as OneReviewModel
from tests.test_outline_flow import _material


class Model(OneReviewModel):
    """LLM giả cho phép đối chiếu hai lần."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *replies: Any) -> None:
        super().__init__(monkeypatch, *replies)
        monkeypatch.setattr(settings, "AGENT_MAX_REVISION_LOOPS", 2)


def _turn(*titles: str, done: bool = False, **fields: Any) -> dict:
    return {"slides": [{"title": t} | fields for t in titles], "done": done}


def _missing(*items: str) -> dict:
    return {"approved": False, "score": 6, "missing": list(items)}


async def _write(
    db: AsyncSession, user: User, **section: Any
) -> tuple[list[SlideSpec], list[dict]]:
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

    fields = {"title": "Phần", "minutes": 20, "activity": "knowledge"} | section
    deck, trace = await LectureComposer().write_slides(
        db=db,
        lecture=lecture,
        outline=[OutlineSection(source_section_ids=["sec_01"], **fields)],
        on_event=ignore,
    )
    return deck.slides, trace


def _titles(slides: list[Any]) -> list[str]:
    return [s.title for s in slides]


async def test_writes_until_the_section_is_done(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    model = Model(monkeypatch, _turn("A", "B"), _turn("C"), _turn("D", done=True), APPROVED)

    slides, _ = await _write(db_session, normal_user)

    assert _titles(slides) == ["A", "B", "C", "D"]
    users = [user for _, user in model.calls]
    assert "(chưa có)" in users[0]
    assert '2. {"title":"B"}' in users[1] and '3. {"title":"C"}' in users[2]
    # Tài liệu đứng đầu và giống nhau ở mọi lượt, để máy chủ LLM dùng lại được.
    end = users[0].index("</tai_lieu>")
    assert users[0][:end] == users[1][:end] == users[2][:end]
    assert "đúng" not in users[0].split("Số slide: ")[1].split("\n")[0]


async def test_missing_content_is_added_in_place(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    model = Model(
        monkeypatch,
        _turn("Giải thích", "Câu hỏi", done=True),
        _missing("ví dụ mẫu"),
        _turn("Ví dụ", done=True, insert_after=1),
        APPROVED,
    )

    slides, _ = await _write(db_session, normal_user)

    assert _titles(slides) == ["Giải thích", "Ví dụ", "Câu hỏi"]
    assert "ví dụ mẫu" in model.calls[2][1]
    assert {s.grounding_status for s in slides} == {"grounded"}


async def test_still_missing_is_reported_and_material_gap_is_not_redrafted(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    model = Model(monkeypatch, _turn("A", done=True), _missing("bài tập"), _turn(done=True))
    slides, _ = await _write(db_session, normal_user)
    assert slides[0].grounding_issues == ["Phần này còn thiếu: bài tập"]
    assert model.replies == []

    gap = Model(monkeypatch, _turn("A", done=True), APPROVED | {"material_gaps": ["ví dụ"]})
    slides, trace = await _write(db_session, normal_user)
    assert slides[0].grounding_status == "grounded" and gap.replies == []
    assert [e["material_gaps"] for e in trace if "material_gaps" in e] == [["ví dụ"]]


async def test_loop_stops_when_nothing_new_is_written_or_the_room_is_full(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    # Nói chưa xong nhưng không viết thêm gì.
    Model(monkeypatch, _turn("A"), _turn(), APPROVED)
    assert _titles((await _write(db_session, normal_user))[0]) == ["A"]

    monkeypatch.setattr(settings, "MAX_DECK_SLIDES", 3)
    Model(monkeypatch, _turn("A", "B"), _turn("C", "D"), APPROVED)
    slides, _ = await _write(db_session, normal_user)
    assert _titles(slides) == ["A", "B", "C"]


async def test_added_slides_are_kept_when_the_next_turn_is_empty(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    Model(
        monkeypatch,
        _turn("A", done=True),
        _missing("ví dụ"),
        _turn("Ví dụ"),  # nói còn viết tiếp
        _turn(),  # nhưng lượt sau trống
        APPROVED,
    )

    slides, _ = await _write(db_session, normal_user)

    assert [(s.title, s.grounding_status) for s in slides] == [
        ("A", "grounded"),
        ("Ví dụ", "grounded"),
    ]


async def test_bad_later_turn_keeps_written_slides(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    bad = {"slides": [{"title": ""}]}
    model = Model(monkeypatch, _turn("A"), bad, bad, APPROVED)  # xin sửa một lần vẫn sai
    assert _titles((await _write(db_session, normal_user))[0]) == ["A"]
    assert model.replies == []


async def test_empty_first_turn_is_asked_again_once(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    model = Model(monkeypatch, _turn(done=True), _turn("A"), _turn("B", done=True), APPROVED)
    assert _titles((await _write(db_session, normal_user))[0]) == ["A", "B"]
    assert "chưa có slide nào" in model.calls[1][1] + model.calls[1][0]
    assert "chưa có slide nào" not in model.calls[2][1] + model.calls[2][0]

    model = Model(monkeypatch, _turn(done=True), _turn(done=True))
    with pytest.raises(ValueError, match="không soạn được slide"):
        await _write(db_session, normal_user)
    assert model.replies == []


async def test_failed_fix_request_keeps_written_slides(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    bad = {"slides": [{"title": ""}]}
    error = openai.APITimeoutError(request=httpx.Request("POST", "http://llm"))
    model = Model(monkeypatch, _turn("A"), bad, error, APPROVED)

    assert _titles((await _write(db_session, normal_user))[0]) == ["A"]
    assert model.replies == []


async def test_too_many_slides_for_the_time_is_only_a_warning(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    Model(monkeypatch, _turn("A", "B", "C", done=True), APPROVED)

    slides, trace = await _write(db_session, normal_user, minutes=2)

    assert len(slides) == 3 and {s.grounding_status for s in slides} == {"grounded"}
    assert [e["action"] for e in trace][-1] == "time_warning"


def test_place_slides():
    def draft(title: str, **fields: Any) -> SlideDraft:
        return SlideDraft(title=title, **fields)

    old = [draft("1"), draft("2")]
    new = [
        draft("đầu", insert_after=0),
        draft("2 mới", replaces=2),
        draft("giữa", insert_after=1),
        draft("sai chỗ", insert_after=9),
        draft("thừa"),
    ]

    placed = place_slides(old, new, room=5)

    assert _titles(placed) == ["đầu", "1", "giữa", "2 mới", "sai chỗ"]
    assert _titles(place_slides([draft("cũ")], [draft("mới")], room=1)) == ["mới"]
    assert all(s.replaces is None and s.insert_after is None for s in placed)
    assert json.loads(placed[0].model_dump_json(exclude_defaults=True)) == {"title": "đầu"}


async def test_long_solution_is_split_unless_the_teacher_set_the_slide_count(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    steps = [{"expression": f"x = {n}", "is_latex": True} for n in range(7)]
    solution = _turn("Ví dụ", done=True, elements=[{"type": "step_derivation", "steps": steps}])

    Model(monkeypatch, solution, APPROVED)
    slides, _ = await _write(db_session, normal_user)
    assert _titles(slides) == ["Ví dụ (1/2)", "Ví dụ (2/2)"]
    assert [s.slide_number for s in slides] == [1, 2]

    Model(monkeypatch, solution, APPROVED)
    slides, _ = await _write(db_session, normal_user, slide_count=1)
    assert _titles(slides) == ["Ví dụ"]
