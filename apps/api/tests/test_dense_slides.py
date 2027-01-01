"""Slide quá đầy được tách sang slide mới, không thu nhỏ chữ và không mất nội dung."""

from typing import Any

import pytest

from app.domains.lectures.dense_slides import split_dense_slides
from app.domains.lectures.figure_slides import FIGURE_GUIDE
from app.media.slide_spec import SlideSpec
from tests.test_figure_flow import FIGURE


def _solution(steps: int, **fields: Any) -> SlideSpec:
    element = {
        "type": "step_derivation",
        "title": "Lời giải",
        "steps": [
            {"expression": f"x = {n}", "is_latex": True, "note": f"Ghi chú {n}"}
            for n in range(1, steps + 1)
        ],
    }
    data: dict[str, Any] = {"slide_number": 1, "title": "Ví dụ", "elements": [element]} | fields
    return SlideSpec(**data)


def _step_counts(slides: list[SlideSpec]) -> list[int]:
    return [sum(len(e.steps) for e in slide.elements) for slide in slides]


@pytest.mark.parametrize(
    ("steps", "bullets", "expected"),
    [
        (4, 0, [4]),
        (3, 3, [3]),
        (5, 0, [3, 2]),
        (8, 0, [4, 4]),
        (4, 3, [3, 1]),
        (7, 6, [4, 3, 0]),
    ],
)
def test_steps_are_shared_between_slides(steps: int, bullets: int, expected: list[int]):
    slides = split_dense_slides([_solution(steps, bullets=["Ý"] * bullets)], room=60)
    assert _step_counts(slides) == expected


def test_nothing_is_lost_and_the_conclusion_comes_last():
    slide = _solution(
        7,
        layout="image_split",
        subtitle="Phụ đề",
        bullets=["Ý 1", "Ý 2", "Ý 3", "Ý 4"],
        callout="Ghi nhớ",
        speaker_notes="Ghi chú đứng lớp",
        grounding_issues=["Cần xem lại"],
        source_section_ids=["sec_01"],
        figure=FIGURE.validate_python(next(iter(FIGURE_GUIDE.values()))[1]),
    )
    first, second, last = split_dense_slides([slide], room=60)

    assert [s.title for s in (first, second, last)] == [f"Ví dụ ({n}/3)" for n in (1, 2, 3)]
    assert (
        len({s.slide_id for s in (first, second, last)}) == 3 and first.slide_id == slide.slide_id
    )
    steps = [step for s in (first, second, last) for e in s.elements for step in e.steps]
    assert [step.expression for step in steps] == [s.expression for s in slide.elements[0].steps]
    assert [step.label for step in steps] == [f"Bước {n}" for n in range(1, 8)]
    # Slide không có hình thì không giữ bố cục chừa chỗ cho hình.
    assert (first.figure, first.layout, first.bullets, first.callout) == (
        None,
        "formula_walkthrough",
        [],
        None,
    )
    assert (last.figure, last.layout) == (slide.figure, "image_split")
    assert (last.bullets, last.callout) == (slide.bullets, slide.callout)
    assert first.speaker_notes == "Ghi chú đứng lớp" and first.subtitle == "Phụ đề"
    for page in (first, second, last):
        assert page.source_section_ids == ["sec_01"]
        assert page.grounding_issues == ["Cần xem lại"]
    assert first.grounding_issues is not last.grounding_issues


def test_labels_written_by_the_ai_are_kept():
    slide = _solution(5)
    slide.elements[0].steps[4].label = "Kết luận"
    slides = split_dense_slides([slide], room=60)
    assert slides[1].elements[0].steps[-1].label == "Kết luận"


def test_a_full_deck_is_not_split():
    slides = [_solution(8), _solution(8)]
    assert split_dense_slides(slides, room=2) == slides
    assert len(split_dense_slides(slides, room=3)) == 3


@pytest.mark.parametrize(
    "fields",
    [{"layout": "two_column"}, {"code_block": "print(1)"}, {"teacher_edited": True}],
)
def test_other_slides_are_left_alone(fields: dict[str, Any]):
    slide = _solution(8, **fields)
    assert split_dense_slides([slide], room=60) == [slide]


def test_a_long_title_still_fits_the_field():
    first, _ = split_dense_slides([_solution(8, title="a" * 160)], room=60)
    assert len(first.title) == 160 and first.title.endswith(" (1/2)")


THEOREM = {
    "type": "theorem_box",
    "kind": "definition",
    "title": "Hai tập hợp bằng nhau",
    "hypothesis": "Mỗi phần tử của T cũng là phần tử của tập hợp S và ngược lại",
    "conclusion": "Kí hiệu là S = T. Nếu S ⊂ T và T ⊂ S thì S = T.",
}
PITFALL = {
    "type": "pitfall_alert",
    "title": "Đếm trùng tên",
    "mistake": "Cộng số tên của hai danh sách rồi lấy 12 trừ đi.",
    "fix": "Lập tập hợp A ∪ B trước, mỗi thành viên chỉ đếm một lần.",
}
LEGEND = {
    "type": "formula_legend",
    "formula_latex": "a \\in S",
    "items": [{"symbol": "a", "meaning": "phần tử"}, {"symbol": "S", "meaning": "tập hợp"}],
}


def _steps(count: int) -> dict[str, Any]:
    return _solution(count).elements[0].model_dump()


def _kinds(slides: list[SlideSpec]) -> list[list[str]]:
    return [[element.type for element in slide.elements] for slide in slides]


def test_a_slide_with_several_blocks_is_split_in_order():
    """Như slide thật của bài Tập hợp: định nghĩa, lời giải 5 bước, công thức và 4 ý."""
    slide = _solution(
        0,
        elements=[THEOREM, _steps(5)],
        formula_latex="S = T",
        bullets=["Ý thứ nhất " * 12, "Ý hai", "Ý ba", "Ý bốn"],
        callout="Ghi nhớ",
    )
    pages = split_dense_slides([slide], room=60)

    assert len(pages) > 1
    steps = [s for p in pages for e in p.elements if e.type == "step_derivation" for s in e.steps]
    assert [step.expression for step in steps] == [f"x = {n}" for n in range(1, 6)]
    assert [step.label for step in steps] == [f"Bước {n}" for n in range(1, 6)]
    assert pages[0].elements[0].type == "theorem_box" and pages[0].formula_latex == "S = T"
    assert all(page.formula_latex is None and not page.subtitle for page in pages[1:])
    assert all(not page.bullets and page.callout is None for page in pages[:-1])
    assert (pages[-1].bullets, pages[-1].callout) == (slide.bullets, "Ghi nhớ")


def test_blocks_other_than_solutions_are_kept_whole():
    slide = _solution(0, elements=[PITFALL, THEOREM], bullets=["Ý 1", "Ý 2", "Ý 3", "Ý 4"])
    pages = split_dense_slides([slide], room=60)
    assert sum(_kinds(pages), []) == ["pitfall_alert", "theorem_box"]
    assert len(pages) == 2


def test_a_slide_that_fits_is_not_split():
    slide = _solution(0, elements=[THEOREM], bullets=["Ý 1", "Ý 2", "Ý 3"])
    assert split_dense_slides([slide], room=60) == [slide]


def test_text_the_block_already_shows_is_dropped_only_when_crowded():
    repeated = "Nếu S ⊂ T và T ⊂ S thì S = T"
    fields: dict[str, Any] = {"elements": [THEOREM, LEGEND], "formula_latex": "a \\in S"}
    crowded = _solution(0, bullets=[repeated, "Ý hai", "Ý ba", "Ý bốn"], **fields)
    pages = split_dense_slides([crowded], room=60)
    assert pages[0].formula_latex is None
    assert pages[-1].bullets == ["Ý hai", "Ý ba", "Ý bốn"]

    roomy = _solution(0, elements=[THEOREM], bullets=[repeated])
    assert split_dense_slides([roomy], room=60) == [roomy]
