"""Khối slide của gói môn đi qua PowerPoint, HTML, PNG, AI và cấu hình gói."""

import io
import json
from typing import Any, Literal

import pytest
from pptx import Presentation
from pydantic import Field, ValidationError

from app.domains.lectures.composer import SlideDraft
from app.domains.lectures.element_prompt import element_rule, filter_ai_elements
from app.domains.lectures.pack_assistant import PackAssistantService
from app.domains.lectures.packs import _known_elements
from app.domains.lectures.schemas import (
    GeneratePackDraftRequest,
    SlideInput,
    SubjectPackDraft,
)
from app.domains.lectures.standards_check import (
    Requirement,
    SubjectStandards,
    find_missing_outputs,
)
from app.media.element_outline import ElementOutline, OutlineLine, outline_element
from app.media.pptx_exporter import PPTXExporter
from app.media.slide_renderer import SlideRenderer
from app.media.slide_spec import (
    ElementPart,
    SlideDeckSpec,
    SlideSpec,
    ThemeTokens,
    UnknownElement,
    visible_text,
)
from app.ports import BlockModule, SubjectModule
from app.ports.registry import use_modules
from tests.test_ports import manifest


class NoteElement(ElementPart):
    """Ghi chú nhịp thơ và biện pháp tu từ."""

    type: Literal["demo.note"]
    text: str = Field(min_length=1, max_length=200)
    extra: str | None = None


class FormulaBlockElement(ElementPart):
    type: Literal["demo.formula"]
    expr: str = Field(min_length=1)


NOTE = {"type": "demo.note", "text": "Nhịp thơ 2/2/2"}
FORMULA_BLOCK = {"type": "demo.formula", "expr": "E = mc^2"}


def _note_outline(el: NoteElement) -> ElementOutline:
    lines = [OutlineLine(el.text)]
    if el.extra:
        lines.append(OutlineLine(el.extra, label="Mở rộng"))
    return ElementOutline("demo.note", "Chú giải", tuple(lines))


def _broken_outline(_el: Any) -> ElementOutline:
    raise RuntimeError("Hàm outline bị lỗi")


MODULE = SubjectModule(
    manifest("demo"),
    blocks=(
        BlockModule(
            type="demo.note",
            model=NoteElement,
            outline=_note_outline,
            prompt_example=NOTE,
        ),
        BlockModule(
            type="demo.formula",
            model=FormulaBlockElement,
            outline=lambda el: ElementOutline(
                "demo.formula", "Biểu thức", (OutlineLine(el.expr, kind="formula"),)
            ),
            prompt_example=FORMULA_BLOCK,
        ),
    ),
)

BROKEN_MODULE = SubjectModule(
    manifest("demo"),
    blocks=(
        BlockModule(
            type="demo.note",
            model=NoteElement,
            outline=_broken_outline,
            prompt_example=NOTE,
        ),
    ),
)


def _deck(*elements: dict[str, Any]) -> SlideDeckSpec:
    slide = SlideSpec.model_validate(
        {"slide_number": 1, "title": "Việt Bắc", "elements": list(elements)}
    )
    return SlideDeckSpec(deck_title="Bài giảng", slides=[slide])


def _pptx_text(deck: SlideDeckSpec) -> tuple[str, str]:
    data = PPTXExporter().export(deck)
    [slide] = Presentation(io.BytesIO(data)).slides
    shown = "\n".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)
    notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
    return shown, notes


def _html_section(deck: SlideDeckSpec) -> str:
    page = SlideRenderer().render_html_deck(deck).decode("utf-8")
    return page[page.index("<section") : page.rindex("</section>")]


def _png(deck: SlideDeckSpec) -> bytes:
    return SlideRenderer().render_slide_png(
        slide=deck.slides[0], theme=ThemeTokens(), deck_title="Bài giảng", total_slides=1
    )


# --- PowerPoint, HTML, PNG ------------------------------------------------------------------------


def test_pack_block_exports_to_pptx_html_and_png():
    with use_modules(MODULE):
        deck = _deck(NOTE)
        shown, _ = _pptx_text(deck)
        assert "Chú giải" in shown and "Nhịp thơ 2/2/2" in shown

        markup = _html_section(deck)
        assert "Chú giải" in markup and "Nhịp thơ 2/2/2" in markup

        assert _png(deck) != _png(_deck())


def test_removed_pack_block_exports_as_plain_text():
    with use_modules(MODULE):
        stored = _deck(NOTE).model_dump(mode="json")

    with use_modules():
        reopened = SlideDeckSpec.model_validate(stored)
        assert isinstance(reopened.slides[0].elements[0], UnknownElement)

        shown, _ = _pptx_text(reopened)
        assert "Nhịp thơ 2/2/2" in shown
        assert "demo.note" not in shown

        markup = _html_section(reopened)
        assert "Nhịp thơ 2/2/2" in markup
        assert "demo.note" not in markup

        assert _png(reopened) != _png(_deck())


def test_broken_pack_outline_falls_back_to_data_strings():
    with use_modules(BROKEN_MODULE):
        deck = _deck({"type": "demo.note", "text": "Âm hưởng ngọt ngào", "extra": "Khổ 1"})
        outline = outline_element(deck.slides[0].elements[0])
        lines = [line.text for line in outline.lines]
        assert lines == ["Âm hưởng ngọt ngào", "Khổ 1"]
        assert "demo.note" not in lines
        assert "Âm hưởng ngọt ngào" in visible_text(deck.slides[0])

        shown, _ = _pptx_text(deck)
        assert "Âm hưởng ngọt ngào" in shown and "Khổ 1" in shown


def test_html_escapes_pack_block_text():
    with use_modules(MODULE):
        markup = _html_section(_deck({"type": "demo.note", "text": "<script>alert(1)</script>"}))
        assert "<script>alert(1)" not in markup


# --- AI & Schema ----------------------------------------------------------------------------------


def test_element_rule_and_filter_accept_plugged_pack_blocks():
    with use_modules(MODULE):
        rule = element_rule(["demo.note"])
        assert "demo.note" in rule
        assert json.dumps(NOTE, ensure_ascii=False) in rule

        filtered = filter_ai_elements([NOTE])
        assert len(filtered) == 1 and isinstance(filtered[0], NoteElement)

        draft = SlideDraft(title="Việt Bắc", elements=[NOTE])
        assert len(draft.elements) == 1 and isinstance(draft.elements[0], NoteElement)


def test_ai_cannot_create_unknown_elements():
    with use_modules():
        assert element_rule(["demo.note"]) == ""
        assert filter_ai_elements([NOTE]) == []
        draft = SlideDraft(title="Việt Bắc", elements=[NOTE])
        assert draft.elements == []


def test_slide_spec_json_schema_stays_compact():
    schema_text = json.dumps(SlideSpec.model_json_schema())
    assert "TheoremBoxElement" not in schema_text
    assert "UnknownElement" not in schema_text


def test_pack_block_names_accepted_in_schemas_packs_and_assistant():
    draft = PackAssistantService._build_mock_draft(GeneratePackDraftRequest(subject_name="Văn học"))
    payload = draft.model_dump(mode="json") | {"preferred_elements": ["demo.note", "khoi_la"]}

    with use_modules(MODULE):
        assert _known_elements(["demo.note", "khoi_la"]) == ["demo.note"]
        parsed = PackAssistantService._parse_draft(json.dumps(payload))
        assert parsed.preferred_elements == ["demo.note"]
        SubjectPackDraft.model_validate(payload | {"preferred_elements": ["demo.note"]})

        # SlideInput nhận khối hợp lệ của gói và báo lỗi nếu sai.
        valid_input = SlideInput(title="Slide", elements=[NOTE])
        assert isinstance(valid_input.elements[0], NoteElement)
        with pytest.raises(ValidationError):
            SlideInput(title="Slide", elements=[{"type": "demo.note", "text": ""}])

    with use_modules():
        assert _known_elements(["demo.note"]) == []
        with pytest.raises(ValidationError):
            SubjectPackDraft.model_validate(payload | {"preferred_elements": ["demo.note"]})
        # Khi gói đã rút, SlideInput vẫn giữ được UnknownElement hợp lệ để giáo viên lưu bài.
        unknown_input = SlideInput(title="Slide", elements=[NOTE])
        assert isinstance(unknown_input.elements[0], UnknownElement)


def test_standards_check_reads_formula_signal_from_pack_block():
    standards = SubjectStandards(required_outputs=[Requirement(label="Công thức", signal="formula")])
    with use_modules(MODULE):
        assert find_missing_outputs(standards, _deck(FORMULA_BLOCK)) == []
        assert find_missing_outputs(standards, _deck(NOTE)) == ["Công thức"]
