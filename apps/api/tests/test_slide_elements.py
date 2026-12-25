"""Khối chuyên môn trên slide (PR-DS-02): khớp bản TypeScript, và một khối hỏng không làm hỏng bài."""

import re
from pathlib import Path
from typing import Any, get_args

import pytest
from pydantic import BaseModel, ValidationError

from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS
from app.domains.lectures.schemas import SlideInput
from app.media.slide_spec import (
    MAX_SLIDE_ELEMENTS,
    SLIDE_ELEMENT_MODELS,
    BackgroundMotif,
    SlideDeckSpec,
    SlideSpec,
)

ELEMENTS_TS = (
    Path(__file__).resolve().parents[3] / "packages/design-system/src/types/elements.ts"
)
SIDE = {"heading": "Nguyên nhân", "items": ["Lạm phát"]}
SAMPLES: dict[str, dict[str, Any]] = {
    "theorem_box": {"variant": "law", "conclusion": "Khi $a = 0$ thì vật đứng yên"},
    "formula_legend": {
        "formula_latex": "F = ma",
        "quantities": [{"symbol_latex": "F", "meaning": "Lực", "unit": "N"}],
    },
    "step_derivation": {"steps": [{"content": "$2x = 4$", "note": "Chia hai vế cho 2"}]},
    "pitfall_alert": {"message": "Quên đổi đơn vị"},
    "code_spotlight": {"code": "print(1)", "language": "python", "highlight_lines": [1]},
    "io_trace": {"input": "", "output": "1"},
    "flow_diagram": {"nodes": [{"label": "A", "edge_label": "gọi"}, {"label": "B"}, {"label": "C"}]},
    "complexity_chips": {"time_complexity": "O(n)", "trade_offs": ["Tốn bộ nhớ"]},
    "stat_cards": {
        "cards": [
            {"value": "+18.5%", "description": "Tăng trưởng", "source_section_id": "sec_01"},
            {"value": "$5", "description": "Giá"},
        ]
    },
    "timeline_strip": {"milestones": [{"time": "1986", "description": "Đổi mới"}]},
    "cause_effect_matrix": {"relation": "cause_effect", "left": SIDE, "right": SIDE},
    "source_quote": {"quote": "Điều 14", "attribution": "Hiến pháp"},
    "vocab_card": {"word": "leaf", "ipa": "/liːf/", "meaning": "lá"},
    "grammar_pattern": {"parts": [{"text": "have + V3", "role": "Động từ"}]},
    "dialogue_bubbles": {"turns": [{"speaker": "A", "text": "Hi"}]},
    "error_correction_pair": {"incorrect": "He go", "correct": "He goes"},
    "objective_list": {"objectives": [{"text": "Nêu được", "bloom_level": "remember"}]},
    "key_takeaways": {"items": ["Lá cần sáng"]},
    "mini_quiz": {"question": "1 + 1?", "options": ["1", "2", "3"], "correct_index": 1},
}


def _slide(**fields: Any) -> dict:
    return {"slide_number": 1, "title": "Slide"} | fields


def _element(kind: str, **fields: Any) -> dict:
    return {"type": kind} | SAMPLES[kind] | fields


def _python_fields(model: type[BaseModel]) -> set[tuple[str, bool]]:
    """(tên trường, có bắt buộc không) của model và các model con."""
    found = set()
    for name, field in model.model_fields.items():
        found.add((name, field.is_required()))
        for child in (field.annotation, *get_args(field.annotation)):
            if isinstance(child, type) and issubclass(child, BaseModel):
                found |= _python_fields(child)
    return found


def test_elements_match_the_typescript_types():
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", ELEMENTS_TS.read_text("utf-8"), flags=re.DOTALL)
    blocks = re.findall(
        r'interface \w+ extends ElementBase<"(\w+)"> \{(.*?)\n\}', source, flags=re.DOTALL
    )
    typescript = {
        kind: {(name, not optional) for name, optional in re.findall(r"(\w+)(\??):", body)}
        for kind, body in blocks
    }
    # type và title nằm ở ElementBase bên TypeScript.
    shared = {("type", True), ("title", False)}
    python = {
        kind: _python_fields(model) - shared for kind, model in SLIDE_ELEMENT_MODELS.items()
    }
    assert len(python) == 19
    assert python == typescript

    motifs = re.search(r"type BackgroundMotif =(.*?);", source, flags=re.DOTALL).group(1)
    assert set(re.findall(r'"(\w+)"', motifs)) == set(get_args(BackgroundMotif))

    packs = dict(re.findall(r"(\w+): \{\s*label: [^\[]*subject_packs: \[([^\]]*)\]", source))
    assert packs.keys() == python.keys()
    for pack in BUILTIN_SUBJECT_PACKS.values():
        suggested = {kind for kind, names in packs.items() if f'"{pack.id}"' in names}
        assert set(pack.preferred_elements) == suggested, pack.id


@pytest.mark.parametrize("kind", SAMPLES)
def test_every_element_survives_saving_and_reading(kind: str):
    slide = SlideSpec.model_validate(_slide(elements=[_element(kind)]))
    [element] = slide.elements
    assert isinstance(element, SLIDE_ELEMENT_MODELS[kind])
    assert SlideSpec.model_validate_json(slide.model_dump_json()) == slide


def test_old_and_new_decks_are_readable():
    old = SlideDeckSpec.model_validate({"deck_title": "Bài cũ", "slides": [_slide()]})
    assert (old.background_motif, old.slides[0].elements) == ("none", [])

    new = SlideDeckSpec.model_validate(
        {
            "deck_title": "Bài mới",
            "background_motif": "clean_cards",
            "slides": [_slide(elements=[_element("vocab_card")])],
        }
    )
    assert new.background_motif == "clean_cards"
    assert new.slides[0].elements[0].word == "leaf"


@pytest.mark.parametrize(
    "bad",
    [
        {"type": "hologram"},
        {"message": "không có type"},
        "chữ",
        None,
        _element("mini_quiz", correct_index=3),
        _element("flow_diagram", nodes=[{"label": "A"}]),
        _element("pitfall_alert", message="x" * 601),
        _element("pitfall_alert", message="  "),
        {"type": "complexity_chips", "title": "Trống"},
    ],
)
def test_a_bad_element_is_dropped_alone(bad: Any):
    slide = SlideSpec.model_validate(
        _slide(bullets=["Ý"], elements=[_element("theorem_box"), bad, _element("mini_quiz")])
    )
    assert [e.type for e in slide.elements] == ["theorem_box", "mini_quiz"]
    assert slide.bullets == ["Ý"]
    # Giáo viên gửi khối sai thì báo lỗi, không lặng lẽ bỏ.
    with pytest.raises(ValidationError):
        SlideInput(title="Slide", elements=[bad])


@pytest.mark.parametrize(
    ("kind", "optional"),
    [
        ("code_spotlight", "highlight_lines"),
        ("flow_diagram", "is_cycle"),
        ("complexity_chips", "advantages"),
    ],
)
def test_null_in_an_optional_field_keeps_the_element(kind: str, optional: str):
    slide = SlideSpec.model_validate(_slide(elements=[_element(kind, **{optional: None})]))
    assert [e.type for e in slide.elements] == [kind]


@pytest.mark.parametrize("raw", [None, "chữ", {"type": "pitfall_alert"}])
def test_elements_that_are_not_a_list_become_empty(raw: Any):
    assert SlideSpec.model_validate(_slide(elements=raw)).elements == []


def test_extra_elements_are_cut_and_numbers_become_text():
    year = _element("timeline_strip", milestones=[{"time": 1986, "description": "Đổi mới"}])
    slide = SlideSpec.model_validate(_slide(elements=[year] * (MAX_SLIDE_ELEMENTS + 1)))
    assert len(slide.elements) == MAX_SLIDE_ELEMENTS
    assert slide.elements[0].milestones[0].time == "1986"
