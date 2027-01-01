"""AI soạn khối chuyên môn đúng môn, và một khối sai không làm hỏng slide (PR-DS-09)."""

import json
from dataclasses import replace
from typing import Any

import pytest

from app.core.config import settings
from app.domains.lectures.composer import (
    ChapterBlueprint,
    ChapterDraft,
    ChapterSlidesDraft,
    DeckEdit,
    LectureComposer,
    SectionSource,
    SlideDraft,
    _response_format,
    apply_edits,
)
from app.domains.lectures.element_prompt import (
    ELEMENT_EXAMPLES,
    MAX_AI_ELEMENTS,
    element_rule,
)
from app.domains.lectures.pack_assistant import PackAssistantService
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS, SubjectPack
from app.domains.lectures.schemas import GeneratePackDraftRequest, SubjectPackDraft
from app.domains.lectures.standards_check import (
    Requirement,
    SubjectStandards,
    find_missing_outputs,
    mark_ai_questions,
)
from app.media.slide_spec import (
    SLIDE_ELEMENT_MODELS,
    SlideDeckSpec,
    SlideSpec,
    keep_valid_elements,
    visible_elements,
)
from tests.test_slide_elements import SAMPLES

SOURCE = SectionSource(text="Nội dung", citations={"sec_01": "Mục 1"})


def _element(kind: str, **fields: Any) -> dict:
    return {"type": kind} | SAMPLES[kind] | fields


def _chapter(**fields: Any) -> ChapterBlueprint:
    data = {
        "chapter_index": 2,
        "chapter_title": "Phần",
        "learning_goal": "Hiểu bài",
        "minutes": 12,
        "source_section_ids": ["sec_01"],
    }
    return ChapterBlueprint(**data | fields)


def _to_slide(**fields: Any) -> SlideSpec:
    draft = SlideDraft(title="Slide", **fields)
    return LectureComposer._to_slide(draft, _chapter(), SOURCE, True, [])


def _pack(name: str, **changes: Any) -> SubjectPack:
    return replace(BUILTIN_SUBJECT_PACKS[name], **changes)


# --- Prompt ---------------------------------------------------------------------------------------


def test_every_element_has_a_short_valid_example():
    assert set(ELEMENT_EXAMPLES) == set(SLIDE_ELEMENT_MODELS)
    for kind, example in ELEMENT_EXAMPLES.items():
        [element] = keep_valid_elements([example])
        assert element.type == kind
        assert len(json.dumps(example, ensure_ascii=False)) < 450, kind


def test_rule_lists_only_the_elements_of_the_subject():
    assert element_rule([]) == ""
    rule = element_rule(["vocab_card", "khoi_da_bi_bo"])
    assert json.dumps(ELEMENT_EXAMPLES["vocab_card"], ensure_ascii=False) in rule
    assert "theorem_box" not in rule and "khoi_da_bi_bo" not in rule
    for layout in ("title", "two_column", "visual_focus"):
        assert layout in rule
    assert str(MAX_AI_ELEMENTS) in rule


async def _system_prompt(monkeypatch: pytest.MonkeyPatch, pack: SubjectPack) -> str:
    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
    composer, seen = LectureComposer(), []

    async def answer(schema: Any, *, system_prompt: str, **_: Any) -> Any:
        seen.append(system_prompt)
        return schema()

    monkeypatch.setattr(composer, "_call_structured_llm", answer)
    await composer._draft_chapter_slides(
        chapter=_chapter(),
        is_last=False,
        pack=pack,
        source=SOURCE,
        include_images=False,
        language="vi",
        detail_level="balanced",
        revision_feedback="",
        figure_kinds=[],
        written=[],
        room=3,
    )
    return seen[0]


@pytest.mark.parametrize("name", BUILTIN_SUBJECT_PACKS)
async def test_chapter_prompt_teaches_the_elements(monkeypatch: pytest.MonkeyPatch, name: str):
    prompt = await _system_prompt(monkeypatch, _pack(name))
    assert element_rule(BUILTIN_SUBJECT_PACKS[name].preferred_elements) in prompt
    assert "TheoremBoxElement" not in prompt  # schema 19 khối quá dài, chỉ đưa ví dụ


async def test_prompt_without_elements_does_not_mention_them(monkeypatch: pytest.MonkeyPatch):
    prompt = await _system_prompt(monkeypatch, _pack("general", preferred_elements=[]))
    assert "elements" not in prompt


def test_strict_schema_still_allows_elements(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "LLM_STRUCTURED_OUTPUT_MODE", "json_schema")
    schema = _response_format(ChapterSlidesDraft)["json_schema"]["schema"]
    elements = schema["$defs"]["SlideDraft"]["properties"]["elements"]
    assert elements["type"] == "array"
    assert elements["items"] == {"type": "object", "additionalProperties": True}


# --- Nhận kết quả của AI --------------------------------------------------------------------------


def test_one_bad_element_does_not_lose_the_slide():
    bad = {"type": "mini_quiz", "question": "?", "options": ["1"], "correct_index": 9}
    draft = SlideDraft(title="A", elements=[_element("theorem_box"), bad, _element("vocab_card")])
    assert [e.type for e in draft.elements] == ["theorem_box", "vocab_card"]
    for raw in (None, "x", {"type": "vocab_card"}):
        assert SlideDraft(title="A", elements=raw).elements == []


def test_too_many_elements_are_cut():
    draft = SlideDraft(title="A", elements=[_element("key_takeaways")] * 5)
    assert len(draft.elements) == MAX_AI_ELEMENTS == 2


def test_unknown_bloom_level_only_loses_its_label():
    items = [{"text": "Một", "bloom_level": "ghi nhớ"}, {"text": "Hai", "bloom_level": "apply"}]
    [element] = SlideDraft(title="A", elements=[{"type": "objective_list", "items": items}]).elements
    assert [(i.text, i.bloom_level) for i in element.items] == [("Một", None), ("Hai", "apply")]


def test_made_up_source_codes_are_removed():
    quotes = [_element("source_quote", source_section_id=c) for c in ("sec_99", "[sec_01]")]
    slide = _to_slide(elements=quotes)
    assert [e.source_section_id for e in slide.elements] == [None, "sec_01"]
    cards = [
        {"value": "1", "label": "a", "source": source}
        for source in ("sec_77", "sec_01", "Tổng cục Thống kê")
    ]
    [stats] = _to_slide(elements=[{"type": "stat_cards", "items": cards}]).elements
    assert [c.source for c in stats.items] == [None, "sec_01", "Tổng cục Thống kê"]


@pytest.mark.parametrize(
    ("fields", "layout", "kept"),
    [
        ({"layout": "title"}, "bullets", 1),
        ({"layout": "two_column", "left_column": ["a"]}, "two_column", 0),
        ({"layout": "two_column"}, "bullets", 1),
        ({"layout": "visual_focus"}, "image_split", 1),
        ({"layout": "summary"}, "summary", 1),
    ],
)
def test_elements_never_sit_where_nobody_sees_them(fields: dict, layout: str, kept: int):
    slide = _to_slide(elements=[_element("key_takeaways")], **fields)
    assert (slide.layout, len(slide.elements)) == (layout, kept)
    assert visible_elements(slide) == slide.elements


@pytest.mark.parametrize(
    ("fields", "layout"),
    [
        ({"bullets": ["a"]}, "bullets"),
        ({"formula_latex": "x^2"}, "bullets"),
        ({"code_block": "x = 1"}, "bullets"),
        ({"left_column": ["a"], "right_column": ["b"]}, "two_column"),
        ({"subtitle": "Lớp 10", "callout": "Mục tiêu"}, "title"),
    ],
)
def test_title_layout_never_hides_content(fields: dict, layout: str):
    slide = _to_slide(layout="title", **fields)
    assert slide.layout == layout
    for name, value in fields.items():
        assert getattr(slide, name) == value


def test_columns_join_the_bullets_when_a_title_slide_has_both():
    slide = _to_slide(layout="title", bullets=["a"], left_column=["b"], right_column=["c"])
    assert (slide.layout, slide.bullets) == ("bullets", ["a", "b", "c"])
    assert (slide.left_column, slide.right_column) == ([], [])


def test_polishing_a_slide_into_a_title_keeps_its_bullets():
    chapter = ChapterDraft(
        chapter=_chapter(),
        source=SOURCE,
        room=3,
        slides=[SlideDraft(title="Cũ", bullets=["a"])],
        issues=[],
        rank=(True, True, 0, 9.0),
        trace=[],
    )
    edit = DeckEdit(action="replace", slide_number=1, slide={"layout": "title"})
    [new] = apply_edits(chapter, [edit], 1)
    assert (new.layout, new.bullets) == ("bullets", ["a"])


def test_polishing_another_field_keeps_the_elements():
    old = SlideDraft(title="Cũ", elements=[_element("flow_diagram")])
    chapter = ChapterDraft(
        chapter=_chapter(),
        source=SOURCE,
        room=3,
        slides=[old],
        issues=[],
        rank=(True, True, 0, 9.0),
        trace=[],
    )
    edit = DeckEdit(action="replace", slide_number=1, slide={"title": "Mới"})
    [new] = apply_edits(chapter, [edit], 1)
    assert (new.title, new.elements) == ("Mới", old.elements)
    # AI đọc lại slide đã viết dưới dạng JSON, mũi tên phải còn tên trường "from".
    assert '"from":"a"' in old.model_dump_json(exclude_defaults=True)


# --- Chế độ giả lập -------------------------------------------------------------------------------


def _mock_slides(pack: SubjectPack, **chapter: Any) -> list[SlideSpec]:
    blueprint = _chapter(**chapter)
    draft = LectureComposer._mock_chapter_slides(
        chapter=blueprint,
        is_last=False,
        pack=pack,
        grounded_context="Nội dung",
        include_images=True,
        images=[],
        figure_kinds=[],
    )
    return [LectureComposer._to_slide(s, blueprint, SOURCE, True, []) for s in draft.slides]


@pytest.mark.parametrize("name", BUILTIN_SUBJECT_PACKS)
def test_mock_mode_writes_an_element_of_the_subject(name: str):
    pack = _pack(name)
    kinds = [e.type for s in _mock_slides(pack, slide_count=4) for e in visible_elements(s)]
    assert kinds and set(kinds) <= set(pack.preferred_elements)


def test_mock_mode_without_elements():
    slides = _mock_slides(_pack("general", preferred_elements=[]), slide_count=4)
    assert all(not s.elements for s in slides)


# --- Kiểm tra đầu ra ------------------------------------------------------------------------------


def _deck(*elements: dict) -> SlideDeckSpec:
    slide = SlideSpec(slide_number=1, title="Bài", elements=list(elements))
    return SlideDeckSpec(deck_title="Bài", slides=[slide])


@pytest.mark.parametrize(
    ("signal", "element"),
    [
        ("formula", _element("formula_legend")),
        ("formula", _element("step_derivation")),
        ("formula", _element("theorem_box")),  # câu có $...$
        ("code", _element("code_spotlight")),
        ("question", _element("mini_quiz", question="Chọn đáp án đúng")),
    ],
)
def test_elements_count_as_required_outputs(signal: str, element: dict):
    standards = SubjectStandards(required_outputs=[Requirement(label="Cần có", signal=signal)])
    assert find_missing_outputs(standards, _deck()) == ["Cần có"]
    assert find_missing_outputs(standards, _deck(element)) == []


def test_money_is_not_a_formula():
    standards = SubjectStandards(required_outputs=[Requirement(label="Cần có", signal="formula")])
    assert find_missing_outputs(standards, _deck(_element("stat_cards"))) == ["Cần có"]


def test_only_real_questions_are_flagged():
    code = _element("code_spotlight", code="x = a ? b : c?", language="js")
    quiz = _element("mini_quiz", question="Vật đứng yên khi nào?")
    slides = [
        SlideSpec(slide_number=n, title="Bài", elements=[e], grounding_status="grounded")
        for n, e in enumerate((code, quiz), start=1)
    ]
    mark_ai_questions(slides, "Tài liệu không có câu hỏi")
    assert [s.grounding_status for s in slides] == ["grounded", "needs_review"]


# --- Trợ lý tạo môn học ---------------------------------------------------------------------------


def test_pack_assistant_drops_unknown_choices():
    draft = PackAssistantService._build_mock_draft(GeneratePackDraftRequest(subject_name="Vẽ"))
    raw = draft.model_dump(mode="json") | {
        "preferred_elements": ["vocab_card", "linh_tinh", "vocab_card"],
        "background_motif": "hoa_la",
        "visual_style_prompt": "x" * 5000,
    }
    parsed = PackAssistantService._parse_draft(json.dumps(raw))
    assert parsed.preferred_elements == ["vocab_card"]
    assert parsed.background_motif == "none"
    assert parsed.name == "Vẽ" and len(parsed.visual_style_prompt) <= 1000


def test_pack_assistant_schema_shows_the_three_fields():
    fields = SubjectPackDraft.model_json_schema()["properties"]
    assert {"preferred_elements", "background_motif", "visual_style_prompt"} <= fields.keys()


@pytest.mark.parametrize(
    ("subject", "kind", "motif"),
    [
        ("Toán 10", "theorem_box", "blueprint_grid"),
        ("Lập trình Python", "code_spotlight", "terminal_dots"),
        ("Tiếng Anh giao tiếp", "vocab_card", None),
        ("Kỹ năng mềm", "key_takeaways", None),
    ],
)
def test_mock_pack_picks_elements(subject: str, kind: str, motif: str | None):
    draft = PackAssistantService._build_mock_draft(GeneratePackDraftRequest(subject_name=subject))
    assert kind in draft.preferred_elements
    assert draft.visual_style_prompt
    assert motif is None or draft.background_motif == motif
