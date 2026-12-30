"""Lời giải dài được tách sang slide mới, không thu nhỏ chữ và không mất nội dung."""

from typing import Any

import pytest

from app.domains.lectures.figure_slides import FIGURE_GUIDE
from app.domains.lectures.long_solutions import split_long_solutions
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
    slides = split_long_solutions([_solution(steps, bullets=["Ý"] * bullets)], room=60)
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
    first, second, last = split_long_solutions([slide], room=60)

    assert [s.title for s in (first, second, last)] == [f"Ví dụ ({n}/3)" for n in (1, 2, 3)]
    assert len({s.slide_id for s in (first, second, last)}) == 3 and first.slide_id == slide.slide_id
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
    slides = split_long_solutions([slide], room=60)
    assert slides[1].elements[0].steps[-1].label == "Kết luận"


def test_a_full_deck_is_not_split():
    slides = [_solution(8), _solution(8)]
    assert split_long_solutions(slides, room=2) == slides
    assert len(split_long_solutions(slides, room=3)) == 3


@pytest.mark.parametrize(
    "fields",
    [{"layout": "two_column"}, {"code_block": "print(1)"}, {"teacher_edited": True}],
)
def test_other_slides_are_left_alone(fields: dict[str, Any]):
    slide = _solution(8, **fields)
    assert split_long_solutions([slide], room=60) == [slide]


def test_a_long_title_still_fits_the_field():
    first, _ = split_long_solutions([_solution(8, title="a" * 160)], room=60)
    assert len(first.title) == 160 and first.title.endswith(" (1/2)")
