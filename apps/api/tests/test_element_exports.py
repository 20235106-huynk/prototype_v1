"""Khối chuyên môn có mặt đủ trong HTML, ảnh PNG và PowerPoint (PR-DS-09)."""

import html
import io
import re
from typing import Any

import pytest
from pptx import Presentation
from pptx.util import Pt

from app.media.pptx_exporter import PPTXExporter
from app.media.slide_renderer import SlideRenderer
from app.media.slide_spec import SlideDeckSpec, SlideSpec, ThemeTokens, visible_text
from tests.test_slide_elements import SAMPLES

ANSWER = "Đáp án: B"


def _element(kind: str, **fields: Any) -> dict:
    return {"type": kind} | SAMPLES[kind] | fields


def _deck(*elements: dict, **fields: Any) -> SlideDeckSpec:
    slide = SlideSpec(**{"slide_number": 1, "title": "Slide", "elements": list(elements)} | fields)
    return SlideDeckSpec(deck_title="Bài", slides=[slide])


def _flat(text: str) -> str:
    """Bỏ dấu $ và khoảng trắng thừa để so nội dung."""
    return " ".join(text.replace("$", " ").split())


def _pieces(deck: SlideDeckSpec) -> list[str]:
    title, *lines = visible_text(deck.slides[0]).splitlines()
    assert title == "Slide" and lines
    return [_flat(line) for line in lines if line.strip()]


# --- HTML -----------------------------------------------------------------------------------------


def _html(deck: SlideDeckSpec) -> str:
    page = SlideRenderer().render_html_deck(deck).decode()
    return page[page.index("<section") : page.rindex("</section>")]


def _html_text(markup: str) -> str:
    return _flat(html.unescape(re.sub(r"<[^>]*>", " ", markup)))


@pytest.mark.parametrize("kind", SAMPLES)
def test_html_shows_every_text(kind: str):
    deck = _deck(_element(kind), bullets=["Ý thường"])
    text = _html_text(_html(deck))
    for piece in _pieces(deck):
        assert piece in text, piece


def test_html_formulas_are_marked_and_money_is_not():
    markup = _html(_deck(_element("theorem_box"), _element("formula_legend")))
    latex = [html.unescape(x) for x in re.findall(r'data-latex="([^"]*)"', markup)]
    assert {"a = 0", "F = ma"} <= set(latex)
    markup = _html(_deck(_element("stat_cards")))
    assert "$5" in markup and "data-latex" not in markup


def test_html_hides_the_quiz_answer_until_asked():
    markup = _html(_deck(_element("mini_quiz")))
    details = re.search(r"<details.*?</details>", markup, flags=re.DOTALL).group()
    assert ANSWER in _html_text(details)
    assert ANSWER not in _html_text(markup.replace(details, ""))


def test_html_escapes_text():
    vocab = {"type": "vocab_card", "items": [{"term": "<script>x</script>", "meaning": "a"}]}
    markup = _html(_deck(vocab, _element("key_takeaways", items=['$"><img src=x>$'])))
    assert "<script>x" not in markup and "<img src=x" not in markup


@pytest.mark.parametrize("layout", ["title", "two_column", "visual_focus"])
def test_layouts_that_hide_elements_on_the_web_hide_them_here(layout: str):
    with_element = _deck(_element("key_takeaways"), layout=layout, bullets=["Ý"])
    assert "Lá cần sáng" not in _html(with_element)
    assert "Lá cần sáng" not in _pptx(with_element)[0]


# --- PNG ------------------------------------------------------------------------------------------


def _png(deck: SlideDeckSpec) -> bytes:
    return SlideRenderer().render_slide_png(
        slide=deck.slides[0], theme=ThemeTokens(), deck_title="Bài", total_slides=1
    )


@pytest.mark.parametrize("kind", SAMPLES)
def test_png_draws_every_element(kind: str):
    assert _png(_deck(_element(kind))) != _png(_deck())


def test_png_draws_different_words_differently():
    one, two = (_png(_deck(_element("key_takeaways", items=[x]))) for x in ("Một", "Hai"))
    assert one != two


# --- PowerPoint -----------------------------------------------------------------------------------


def _open(deck: SlideDeckSpec, image: bytes | None = None):
    data = PPTXExporter().export(deck, {1: image} if image else None)
    return Presentation(io.BytesIO(data))


def _pptx(deck: SlideDeckSpec) -> tuple[str, str]:
    """(chữ trên slide, chữ trong ghi chú)."""
    [slide] = _open(deck).slides
    shown = "\n".join(s.text_frame.text for s in slide.shapes if s.has_text_frame)
    notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
    return shown, notes


@pytest.mark.parametrize("kind", SAMPLES)
def test_pptx_has_every_text(kind: str):
    deck = _deck(_element(kind), bullets=["Ý thường"])
    shown, notes = _pptx(deck)
    everything = _flat(f"{shown}\n{notes}")
    for piece in _pieces(deck):
        assert piece in everything, piece


def test_pptx_keeps_the_quiz_answer_in_the_notes():
    shown, notes = _pptx(_deck(_element("mini_quiz", explanation="Đếm ngón tay")))
    assert ANSWER in notes and "Đếm ngón tay" in notes
    assert "Đáp án" not in shown and "Đếm ngón tay" not in shown


def test_pptx_draws_the_main_formula_as_a_picture():
    [slide] = _open(_deck(_element("formula_legend"))).slides
    assert any(shape.shape_type == 13 for shape in slide.shapes)
    assert "F = ma" in _pptx(_deck(_element("formula_legend")))[1]


def test_pptx_writes_simple_inline_math_as_plain_text():
    item = r"Lực $\vec{F} = m \cdot \vec{a}$, một nửa là $\frac{1}{2}$, giá $5"
    shown, _ = _pptx(_deck(_element("key_takeaways", items=[item])))
    assert "\\" not in shown and "1/2" in shown and "giá $5" in shown
    assert shown.count("$") == 1


LONG = "Giáo viên cần nhắc lại ý này thật chậm để cả lớp kịp ghi vào vở trước khi sang phần sau"
LONG_ELEMENTS = [
    {"type": "key_takeaways", "items": [LONG] * 8},
    {"type": "vocab_card", "items": [{"term": "leaf", "meaning": LONG, "example": LONG}] * 8},
    {"type": "step_derivation", "steps": [{"expression": LONG, "note": LONG}] * 6},
    {"type": "code_spotlight", "code": "print(1)\n" * 30, "language": "python"},
    {"type": "mini_quiz", "question": LONG, "options": [LONG] * 4, "correct_index": 0},
]


@pytest.mark.parametrize("fields", [{}, {"bullets": [LONG] * 4, "callout": LONG}])
@pytest.mark.parametrize("element", LONG_ELEMENTS, ids=lambda e: e["type"])
def test_long_elements_stay_inside_the_slide(element: dict, fields: dict):
    presentation = _open(_deck(element, **fields))
    [slide] = presentation.slides
    for shape in slide.shapes:
        assert shape.left >= 0 and shape.top >= 0 and shape.width > 0 and shape.height > 0
        assert shape.left + shape.width <= presentation.slide_width
        assert shape.top + shape.height <= presentation.slide_height
        for paragraph in shape.text_frame.paragraphs if shape.has_text_frame else []:
            for size in [paragraph.font.size, *(run.font.size for run in paragraph.runs)]:
                assert size is None or size >= Pt(8)


def test_pptx_survives_control_characters():
    shown, _ = _pptx(_deck(_element("key_takeaways", items=["Một\x0bhai\x00"])))
    assert "Một" in shown


# --- Công thức trong chữ thường của slide ---------------------------------------------------------

PROSE = {
    "title": "Hàm số $y = x^2$",
    "subtitle": "Với $a = 1$",
    "bullets": [r"Đỉnh $I(2; -1)$, giá $5"],
    "callout": r"Nhớ $\Delta = b^2$",
}


def test_html_marks_formulas_in_plain_slide_text():
    markup = _html(_deck(**PROSE))
    latex = [html.unescape(x) for x in re.findall(r'data-latex="([^"]*)"', markup)]
    assert latex == ["y = x^2", "a = 1", "I(2; -1)", r"\Delta = b^2"]
    assert "giá $5" in markup and markup.count("$") == 1
    columns = _html(_deck(layout="two_column", left_column=["$a$"], right_column=["$b$"]))
    assert columns.count("data-latex") == 2


def test_html_still_escapes_text_around_formulas():
    markup = _html(_deck(bullets=["<b>đậm</b> $a < b$"]))
    assert "<b>" not in markup and "&lt;b&gt;" in markup and 'data-latex="a &lt; b"' in markup


def test_pptx_writes_formulas_in_plain_slide_text_as_text():
    shown, _ = _pptx(_deck(**PROSE))
    assert "y = x²" in shown and "I(2; -1)" in shown and "Δ = b²" in shown
    assert "giá $5" in shown and shown.count("$") == 1 and "\\" not in shown


def test_png_draws_formulas_as_text():
    assert _png(_deck(bullets=["$x^2$"])) == _png(_deck(bullets=["x²"]))
