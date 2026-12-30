"""Khối slide của gói môn đi qua core: kiểm tra dữ liệu, lưu, đọc thành chữ, và khi gói bị rút."""

from typing import Literal

import pytest
from pydantic import Field

from app.media.element_outline import ElementOutline, OutlineLine, outline_element
from app.media.slide_spec import ElementPart, SlideSpec, visible_text
from app.ports import BlockModule, SubjectModule
from app.ports.registry import use_modules
from tests.test_ports import manifest


class NoteElement(ElementPart):
    type: Literal["demo.note"]
    text: str = Field(min_length=1, max_length=200)


NOTE = {"type": "demo.note", "text": "Nhịp thơ 2/2/2"}
MODULE = SubjectModule(
    manifest("demo"),
    blocks=(
        BlockModule(
            type="demo.note",
            model=NoteElement,
            outline=lambda el: ElementOutline("demo.note", "Chú giải", (OutlineLine(el.text),)),
            prompt_example=NOTE,
        ),
    ),
)
KNOWN = {"type": "key_takeaways", "items": ["Ý cần nhớ"]}


def slide(*elements: dict) -> SlideSpec:
    return SlideSpec.model_validate(
        {"slide_number": 1, "title": "Việt Bắc", "elements": list(elements)}
    )


def saved(spec: SlideSpec) -> list[dict]:
    return spec.model_dump(mode="json")["elements"]


@pytest.fixture
def plugged():
    with use_modules(MODULE):
        yield


def test_block_of_a_pack_is_validated_and_saved(plugged):
    spec = slide(KNOWN, NOTE)
    assert [el.type for el in spec.elements] == ["key_takeaways", "demo.note"]
    assert isinstance(spec.elements[1], NoteElement)
    assert saved(spec)[1] == NOTE


def test_bad_block_of_a_pack_is_dropped_alone(plugged):
    assert [el["type"] for el in saved(slide(KNOWN, {"type": "demo.note", "text": ""}))] == [
        "key_takeaways"
    ]


def test_block_of_a_pack_is_drawn_as_text(plugged):
    spec = slide(NOTE)
    assert outline_element(spec.elements[0]).title == "Chú giải"
    assert "Nhịp thơ 2/2/2" in visible_text(spec)


def test_block_survives_when_its_pack_is_removed():
    with use_modules(MODULE):
        stored = slide(KNOWN, NOTE).model_dump(mode="json")
    with use_modules():
        opened = SlideSpec.model_validate(stored)
        assert saved(opened) == stored["elements"]
        lines = [line.text for line in outline_element(opened.elements[1]).lines]
        assert "Nhịp thơ 2/2/2" in lines
        assert "Nhịp thơ 2/2/2" in visible_text(opened)
        again = opened.model_dump(mode="json")
    with use_modules(MODULE):
        assert isinstance(SlideSpec.model_validate(again).elements[1], NoteElement)


def test_unknown_names_without_a_pack_prefix_are_still_dropped():
    with use_modules():
        assert saved(slide({"type": "khoi_la", "text": "x"}, KNOWN))[0]["type"] == "key_takeaways"
        assert len(slide({"type": "khoi_la", "text": "x"}, KNOWN).elements) == 1


def test_oversized_block_of_a_removed_pack_is_dropped():
    with use_modules():
        assert slide({"type": "demo.note", "text": "x" * 20_000}).elements == []
