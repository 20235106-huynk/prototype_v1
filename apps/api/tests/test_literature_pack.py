"""Gói Ngữ văn: loại tiết, lệnh cho AI, hai khối slide riêng và kiểm tra trích dẫn nguyên văn."""

import io
import json
from pathlib import Path

import httpx
import lecture_packs
import pytest
from pptx import Presentation

from app.domains.lectures.element_prompt import element_rule
from app.domains.lectures.packs import resolve_subject_pack
from app.media.pptx_exporter import PPTXExporter
from app.media.slide_spec import SlideDeckSpec, SlideSpec, visible_text
from app.ports import Chapter, Issue, PackContext, SourceText, SubjectModule
from app.ports.registry import installed

EXCERPT = "literature.annotated_excerpt"
CHECKLIST = "literature.checklist"
SAMPLES = json.loads(
    (Path(lecture_packs.__file__).parent / "literature" / "samples.json").read_text("utf-8")
)
POEM = SourceText(
    "## Văn bản\n\n**BÀI CA MÙA GẶT**\n\nNắng lên vàng óng cánh đồng\n"
    "Gió đưa hương lúa bềnh bồng sang sông\n\nMẹ về gánh nặng hai bông\n\n"
    "Nhà văn viết rằng con đường làng dài hun hút, hai bên là những hàng tre xanh\n"
    "rì rào trong gió chiều. “Quê hương – nơi ta trở về”, ông nói.",
    ("sec_01",),
)
READING = Chapter(index=2, title="Khám phá văn bản", activity="knowledge", minutes=22)
WRITING = Chapter(index=4, title="Bảng kiểm", activity="application", minutes=7)


def literature() -> SubjectModule:
    return installed().subjects["literature"]


def ctx(lesson_type: str = "reading", **options) -> PackContext:
    return PackContext(
        title="Bài ca mùa gặt", grade_level="Lớp 7", lesson_type_id=lesson_type, options=options
    )


def prompts(context: PackContext) -> str:
    hooks = literature().hooks
    parts = [hooks.before_outline(context, "sec_01 Văn bản")]
    parts += [hooks.chapter_prompt(context, chapter, POEM) for chapter in (READING, WRITING)]
    return "\n".join(part.text for part in parts)


def slide(*elements: dict) -> SlideSpec:
    return SlideSpec.model_validate(
        {"slide_number": 1, "title": "Đọc văn bản", "elements": list(elements)}
    )


def excerpt(*lines: str, notes: list[dict] | None = None) -> dict:
    return {"type": EXCERPT, "lines": list(lines), "notes": notes or []}


def quote(text: str) -> dict:
    return {"type": "source_quote", "quote": text}


def check(*elements: dict, source: SourceText = POEM) -> list[Issue]:
    return literature().hooks.after_chapter(ctx(), READING, [slide(*elements)], source)


# --- Môn học và tùy chọn -------------------------------------------------------------------------


async def test_literature_is_a_subject(client: httpx.AsyncClient, db_session):
    pack = {p["id"]: p for p in (await client.get("/api/v1/packs")).json()}["literature"]
    assert pack["name"] == "Ngữ văn"
    assert [t["label"] for t in pack["lesson_types"]] == [
        "Đọc hiểu",
        "Tiếng Việt",
        "Viết",
        "Nói – nghe",
        "Ôn tập",
    ]
    assert {o["label"]: o["lesson_types"] for o in pack["options"]} == {
        "Cách dẫn dắt": ["reading", "review"],
        "Chú giải nghệ thuật": ["reading"],
        "Bảng kiểm đánh giá": ["writing", "speaking"],
    }
    assert len(pack["competency_standards"]) == 2
    assert {EXCERPT, CHECKLIST, "source_quote"} <= set(pack["preferred_elements"])
    assert (await resolve_subject_pack(db_session, "literature")).id == "literature"


def test_every_lesson_type_changes_the_prompt():
    texts = {t.id: prompts(ctx(t.id)) for t in literature().manifest.lesson_types}
    assert set(texts) == {"reading", "vietnamese", "writing", "speaking", "review"}
    assert all(texts.values()) and len(set(texts.values())) == 5


def test_every_option_changes_the_prompt():
    assert prompts(ctx(guidance="open")) == prompts(ctx())
    assert prompts(ctx(guidance="closed")) != prompts(ctx())
    assert EXCERPT in prompts(ctx())
    without_notes = prompts(ctx(annotations=False))
    # Vẫn trích văn bản, chỉ không chú giải.
    assert EXCERPT in without_notes and without_notes != prompts(ctx())
    assert CHECKLIST in prompts(ctx("writing"))
    assert CHECKLIST not in prompts(ctx("writing", checklist=False))


# --- Hai khối slide ------------------------------------------------------------------------------


@pytest.mark.parametrize("block_type", [EXCERPT, CHECKLIST])
def test_samples_shared_with_the_web(block_type: str):
    for data in SAMPLES[block_type]["valid"]:
        [element] = slide(data).elements
        saved = element.model_dump(mode="json", exclude_none=True)
        assert saved == data
    for data in SAMPLES[block_type]["invalid"]:
        assert slide(data).elements == []


def test_ai_sending_one_string_keeps_the_verse_lines():
    data = excerpt() | {"lines": "Nắng lên vàng óng\nGió đưa hương lúa\n\nMẹ về"}
    [element] = slide(data).elements
    assert element.lines == ["Nắng lên vàng óng", "Gió đưa hương lúa", "", "Mẹ về"]


def test_blocks_reach_the_ai_and_powerpoint():
    rule = element_rule([EXCERPT, CHECKLIST])
    assert EXCERPT in rule and CHECKLIST in rule

    spec = slide(SAMPLES[EXCERPT]["valid"][0], SAMPLES[CHECKLIST]["valid"][0])
    text = visible_text(spec)
    data = PPTXExporter().export(SlideDeckSpec(deck_title="Bài", slides=[spec]))
    [page] = Presentation(io.BytesIO(data)).slides
    shown = "\n".join(s.text_frame.text for s in page.shapes if s.has_text_frame)
    shown += page.notes_slide.notes_text_frame.text if page.has_notes_slide else ""
    for words in ("Nắng lên vàng óng cánh đồng", "Từ láy gợi màu lúa chín", "Có câu chủ đề"):
        assert words in text and words in shown


# --- Trích dẫn nguyên văn ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "element",
    [
        excerpt("Nắng lên vàng óng cánh đồng", "Gió đưa hương lúa bềnh bồng sang sông"),
        excerpt("Nắng lên vàng óng cánh đồng,", "", "Mẹ về gánh nặng hai bông."),
        # Văn xuôi bị ngắt dòng trong PDF.
        excerpt("hai bên là những hàng tre xanh rì rào trong gió chiều"),
        quote("con đường làng dài hun hút (...) rì rào trong gió chiều"),
        quote("con đường làng […] trong gió chiều…"),
        quote('"Quê hương - nơi ta trở về"'),
        quote("Nắng lên vàng óng cánh đồng / Gió đưa hương lúa bềnh bồng sang sông"),
    ],
)
def test_exact_quotes_are_quiet(element: dict):
    assert check(element) == []


@pytest.mark.parametrize(
    ("element", "words"),
    [
        (excerpt("Nắng lên vàng óng cánh đồng", "Gió đưa hương cốm bềnh bồng sang sông"), "cốm"),
        (quote("con đường làng ngắn hun hút"), "con đường làng ngắn"),
    ],
)
def test_changed_words_are_reported(element: dict, words: str):
    [issue] = check(element)
    assert issue.index == 0 and words in issue.message and "nguyên văn" in issue.message


def test_joined_verse_lines_are_reported():
    [issue] = check(
        excerpt("Nắng lên vàng óng cánh đồng Gió đưa hương lúa bềnh bồng sang sông")
    )
    assert "ngắt dòng" in issue.message


def test_old_and_new_tone_marks_are_the_same():
    source = SourceText("Trời hoà bình, khoẻ khoắn và thuỷ chung.")
    assert check(quote("Trời hòa bình, khỏe khoắn và thủy chung."), source=source) == []


def test_note_about_words_outside_the_excerpt_is_reported():
    line = "Nắng lên vàng óng cánh đồng"
    good = {"target": "Vàng óng", "text": "Từ láy"}
    bad = {"target": "đỏ rực", "text": "Tính từ"}
    assert check(excerpt(line, notes=[good])) == []
    [issue] = check(excerpt(line, notes=[good, bad]))
    assert "đỏ rực" in issue.message


def test_no_source_text_means_no_check():
    assert check(quote("Câu bất kỳ"), source=SourceText("  ")) == []
