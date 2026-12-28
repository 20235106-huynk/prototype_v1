"""Khối chuyên môn được tính vào lời đọc và video, chỉ khi thật sự được vẽ (PR-DS-04 đến 06)."""

from typing import Any

import pytest

from app.domains.lectures.schemas import RenderOptions
from app.domains.lectures.source import narration_source_hash, video_input_hash
from app.media.slide_spec import SlideDeckSpec, SlideSpec, visible_text

ELEMENTS: dict[str, tuple[dict[str, Any], list[str]]] = {
    "theorem_box": (
        {
            "kind": "law",
            "label": "Quy tắc",
            "title": "Newton II",
            "hypothesis": "Vật chịu lực $F$",
            "conclusion": "Vật thu gia tốc",
            "formula_latex": "F = ma",
        },
        ["Quy tắc", "Newton II", "Vật chịu lực $F$", "Vật thu gia tốc", "F = ma"],
    ),
    "formula_legend": (
        {
            "formula_latex": "F = ma",
            "caption": "Dạng độ lớn",
            "items": [{"symbol": "a", "meaning": "Gia tốc", "unit": "m/s^2"}],
        },
        ["F = ma", "Dạng độ lớn", "a", "Gia tốc", "m/s^2"],
    ),
    "step_derivation": (
        {
            "title": "Giải",
            "steps": [{"label": "Mở đầu", "expression": "2x = 4", "note": "Chia cho 2"}],
        },
        ["Giải", "Mở đầu", "2x = 4", "Chia cho 2"],
    ),
    "pitfall_alert": (
        {"title": "Đơn vị", "mistake": "Quên đổi", "fix": "Đổi về SI", "severity": "danger"},
        ["Đơn vị", "Quên đổi", "Đổi về SI"],
    ),
    "code_spotlight": (
        {
            "code": "print(1)",
            "language": "python",
            "filename": "mot.py",
            "caption": "In số một",
            "highlight_lines": [1],
        },
        ["mot.py", "python", "print(1)", "In số một"],
    ),
    "io_trace": (
        {
            "title": "Chạy thử",
            "input_label": "Nhập",
            "input": "5 3",
            "output_label": "In ra",
            "output": "8",
            "note": "Cộng hai số",
        },
        ["Chạy thử", "Nhập", "5 3", "In ra", "8", "Cộng hai số"],
    ),
    "flow_diagram": (
        {
            "title": "Luồng",
            "nodes": [
                {"id": "n1", "label": "Web", "sublabel": "Giao diện"},
                {"id": "n2", "label": "API"},
                {"id": "n3", "label": "Kho"},
            ],
            "edges": [{"from": "n1", "to": "n2", "label": "HTTP"}],
        },
        ["Luồng", "Web", "Giao diện", "API", "Kho", "HTTP"],
    ),
    "complexity_chips": (
        {
            "time_complexity": "O(n)",
            "space_complexity": "O(1)",
            "pros": ["Nhanh"],
            "tradeoffs": ["Khó đọc"],
        },
        ["O(n)", "O(1)", "Nhanh", "Khó đọc"],
    ),
    # Mã nguồn không nằm trong lời đọc, giống source_citations của slide.
    "stat_cards": (
        {
            "items": [
                {"value": "1986", "label": "Đổi mới", "detail": "Đại hội VI", "source": "sec_01"},
                {"value": "+8%", "label": "Tăng trưởng"},
            ]
        },
        ["1986", "Đổi mới", "Đại hội VI", "+8%", "Tăng trưởng"],
    ),
    "timeline_strip": (
        {
            "title": "Các mốc",
            "milestones": [{"period": "1945", "title": "Độc lập", "description": "Ba Đình"}],
        },
        ["Các mốc", "1945", "Độc lập", "Ba Đình"],
    ),
    "cause_effect_matrix": (
        {
            "left_title": "Nguyên nhân",
            "right_title": "Hệ quả",
            "rows": [{"left": "Cầu giảm", "right": "Giá giảm"}],
        },
        ["Nguyên nhân", "Hệ quả", "Cầu giảm", "Giá giảm"],
    ),
    "source_quote": (
        {"quote": "Tự do", "attribution": "Hiến pháp", "source_section_id": "sec_02"},
        ["Tự do", "Hiến pháp"],
    ),
}
NOT_DRAWN = {"type": "key_takeaways", "items": ["Ý chốt"]}


def _slide(*elements: dict[str, Any], **fields: Any) -> SlideSpec:
    data = {"slide_id": "s1", "slide_number": 1, "title": "T", "bullets": ["B"]} | fields
    return SlideSpec.model_validate(data | {"elements": list(elements)})


def _video_hash(slide: SlideSpec) -> str:
    deck = SlideDeckSpec(deck_title="Bài", slides=[slide])
    return video_input_hash(deck, RenderOptions(), "vi")


@pytest.mark.parametrize("kind", ELEMENTS)
def test_every_word_of_a_drawn_element_is_visible(kind: str):
    fields, words = ELEMENTS[kind]
    lines = visible_text(_slide({"type": kind} | fields)).split("\n")
    assert sorted(lines) == sorted(["T", "B", *words])


@pytest.mark.parametrize("kind", ELEMENTS)
def test_drawn_elements_make_narration_and_video_old(kind: str):
    fields, _ = ELEMENTS[kind]
    plain, with_element = _slide(), _slide({"type": kind} | fields)
    assert narration_source_hash(with_element) != narration_source_hash(plain)
    assert _video_hash(with_element) != _video_hash(plain)


def test_a_look_only_change_makes_the_video_old_but_not_the_narration():
    fields = {"type": "pitfall_alert"} | ELEMENTS["pitfall_alert"][0]
    danger, warning = _slide(fields), _slide(fields | {"severity": "warning"})
    assert narration_source_hash(danger) == narration_source_hash(warning)
    assert _video_hash(danger) != _video_hash(warning)


@pytest.mark.parametrize("layout", ["title", "two_column", "visual_focus"])
def test_elements_do_not_count_on_layouts_that_hide_them(layout: str):
    element = {"type": "pitfall_alert"} | ELEMENTS["pitfall_alert"][0]
    hidden, plain = _slide(element, layout=layout), _slide(layout=layout)
    assert visible_text(hidden) == visible_text(plain)
    assert narration_source_hash(hidden) == narration_source_hash(plain)
    assert _video_hash(hidden) == _video_hash(plain)


def test_elements_without_a_drawing_do_not_count_yet():
    assert visible_text(_slide(NOT_DRAWN)) == "T\nB"
    assert _video_hash(_slide(NOT_DRAWN)) == _video_hash(_slide())
