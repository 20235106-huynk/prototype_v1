"""Test xuất PowerPoint: đọc ngược file bằng python-pptx."""

import io
import uuid
from typing import get_args
from urllib.parse import quote

import httpx
import pytest
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.oxml.ns import qn
from pptx.util import Inches
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.lectures.models import Lecture
from app.media.formula_image import render_formula
from app.media.pptx_exporter import PPTXExporter, fit_font_size
from app.media.slide_spec import (
    SlideDeckSpec,
    SlideLayout,
    SlideSpec,
    resolve_theme,
)
from tests.conftest import auth_headers

LAYOUTS = get_args(SlideLayout)
PPTX_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
NARRATION = "Lời đọc chỉ dành cho video"


def _image(width: int = 400, height: int = 200, kind: str = "PNG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "orange").save(buffer, format=kind)
    return buffer.getvalue()


def _slide(number: int = 1, layout: str = "bullets", **fields) -> SlideSpec:
    fields.setdefault("title", f"Định luật {number}")
    fields.setdefault("narration_script", NARRATION)
    return SlideSpec(slide_number=number, layout=layout, **fields)


def _deck(*slides: SlideSpec, theme: str = "modern_light") -> SlideDeckSpec:
    return SlideDeckSpec(
        deck_title="Bài giảng", theme=resolve_theme(theme), slides=list(slides)
    )


def _export(*slides: SlideSpec, images: dict[int, bytes] | None = None, **deck_fields):
    return Presentation(io.BytesIO(PPTXExporter().export(_deck(*slides, **deck_fields), images)))


def _texts(slide) -> str:
    return "\n".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)


def _notes(slide) -> str:
    return slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""


def _pictures(slide) -> list:
    return [s for s in slide.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]


def _frames(slide) -> list:
    return [
        p for p in slide.placeholders if p.placeholder_format.type == PP_PLACEHOLDER.PICTURE
    ]


def _full_deck() -> list[SlideSpec]:
    content = {
        "title": {"subtitle": "Vật lí lớp mười"},
        "bullets": {"bullets": ["Quán tính của vật", "Khối lượng"]},
        "two_column": {"left_column": ["Cột trái"], "right_column": ["Cột phải"]},
        "image_split": {"bullets": ["Lực ma sát"], "image_hint": "Sơ đồ lực"},
        "visual_focus": {"bullets": ["Trọng lực", "Phản lực", "Ma sát"]},
        "formula_walkthrough": {"formula_latex": r"F = m \cdot a"},
        "code_walkthrough": {"code_block": "def f(x):\n    return x"},
        "summary": {"bullets": ["Ôn lại"], "callout": "Ghi nhớ công thức"},
    }
    return [
        _slide(
            number,
            layout,
            speaker_notes=f"Ghi chú {number}",
            source_citations=["SGK trang 62"],
            **content[layout],
        )
        for number, layout in enumerate(LAYOUTS, start=1)
    ]


@pytest.mark.parametrize(
    "theme", ["academic_dark", "modern_light", "minimal_slate", "stem_blueprint"]
)
def test_eight_layouts_widescreen(theme):
    deck = _full_deck()
    presentation = _export(*deck, theme=theme)

    assert (presentation.slide_width, presentation.slide_height) == (
        Inches(13.333),
        Inches(7.5),
    )
    assert len(presentation.slides) == 8
    for spec, slide in zip(deck, presentation.slides, strict=True):
        # Tiêu đề nằm ở title placeholder thật, giữ đủ dấu tiếng Việt.
        assert slide.shapes.title.text == spec.title
        assert "Nguồn: SGK trang 62" in _texts(slide)
        # Không còn ô trống thừa hiện "Click to add text".
        for placeholder in slide.placeholders:
            if placeholder.placeholder_format.type != PP_PLACEHOLDER.PICTURE:
                assert placeholder.text_frame.text.strip()
        for shape in slide.shapes:
            assert shape.left >= 0 and shape.top >= 0
            assert shape.left + shape.width <= presentation.slide_width
            assert shape.top + shape.height <= presentation.slide_height

    texts = [_texts(slide) for slide in presentation.slides]
    assert "Vật lí lớp mười" in texts[0]
    assert "Cột trái" in texts[2] and "Cột phải" in texts[2]
    assert "Trọng lực" in texts[4]
    assert "def f(x):\n    return x" in texts[6]
    assert "Ghi nhớ công thức" in texts[7]
    background = presentation.slide_master.background.fill.fore_color.rgb
    assert f"#{background}" == resolve_theme(theme).background_color


def test_notes_have_teacher_notes_and_latex_but_never_narration():
    presentation = _export(
        _slide(1, speaker_notes="Hỏi học sinh trước."),
        _slide(2, "formula_walkthrough", formula_latex=r"E = mc^2"),
        _slide(3),
    )
    first, second, third = presentation.slides

    assert _notes(first) == "Hỏi học sinh trước."
    assert _notes(second) == r"Công thức: E = mc^2"
    assert _notes(third) == ""
    for slide in presentation.slides:
        assert NARRATION not in _notes(slide) + _texts(slide)


def test_bullets_are_real_list_items():
    presentation = _export(
        _slide(1, bullets=["Một", "Hai"]),
        _slide(2, "two_column", bullets=["Ba", "Bốn"]),
    )
    for slide in presentation.slides:
        items = [
            paragraph
            for shape in slide.shapes
            if shape.has_text_frame
            for paragraph in shape.text_frame.paragraphs
            if paragraph.text in {"Một", "Hai", "Ba", "Bốn"}
        ]
        assert len(items) == 2
        assert all(p._p.pPr.find(qn("a:buChar")) is not None for p in items)


def test_picture_placeholder_keeps_hint_in_layout_only():
    presentation = _export(
        _slide(1, "image_split", bullets=["a"], image_hint="Ảnh con lắc đơn"),
        _slide(2, "title", image_hint="Ảnh Newton", subtitle="Phụ đề"),
        _slide(3, "image_split"),
    )
    hints = ["Ảnh con lắc đơn", "Ảnh Newton", "Bấm vào biểu tượng để chèn hình"]
    for slide, hint in zip(presentation.slides, hints, strict=True):
        [frame] = _frames(slide)
        # Chữ nằm trên slide sẽ hiện khi chiếu.
        assert frame.text_frame.text == ""
        source = slide.slide_layout.placeholders.get(idx=frame.placeholder_format.idx)
        assert source.text_frame.text == hint
        assert source._element.find(f".//{qn('p:ph')}").get("hasCustomPrompt") == "1"
    assert "Phụ đề" in _texts(presentation.slides[1])
    # Layout thêm vào không được trùng mã, nếu không PowerPoint báo file hỏng.
    layout_ids = [
        item.get("id")
        for item in presentation.slide_master._element.find(qn("p:sldLayoutIdLst"))
    ]
    assert len(layout_ids) == len(set(layout_ids)) == 14


def test_images_are_embedded_with_their_ratio():
    presentation = _export(
        _slide(1, "image_split", bullets=["a"], image_hint="Gợi ý"),
        _slide(2, "visual_focus", bullets=["b"], image_source="drawn"),
        _slide(3, "visual_focus", bullets=["c"]),
        images={1: _image(300, 600, "WEBP"), 2: _image()},
    )
    tall, drawn, empty = presentation.slides

    for slide, ratio in ((tall, 0.5), (drawn, 2.0)):
        [picture] = _pictures(slide)
        assert picture.width / picture.height == pytest.approx(ratio, rel=0.01)
        assert picture.image.content_type == "image/png"
        assert not _frames(slide)
    # Hình vẽ từ thông số nằm trên thẻ trắng.
    assert any(
        shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE
        and str(shape.fill.fore_color.rgb) == "FFFFFF"
        and shape.left < _pictures(drawn)[0].left
        for shape in drawn.shapes
    )
    assert not _pictures(empty) and not _frames(empty)


def test_broken_image_is_treated_as_missing():
    presentation = _export(
        _slide(1, "image_split"),
        _slide(2, "image_split"),
        images={1: b"not an image", 2: _image()[:60]},
    )
    for slide in presentation.slides:
        assert not _pictures(slide)
        assert len(_frames(slide)) == 1


def test_formula_becomes_picture():
    presentation = _export(
        _slide(1, "formula_walkthrough", formula_latex=r"$$\frac{a}{b} \le 1$$")
    )
    [picture] = _pictures(presentation.slides[0])
    assert picture.image.size[0] > 100


@pytest.mark.parametrize(
    "latex",
    [
        r"f(x)=\begin{cases} x \\ -x \end{cases}",
        r"\ce{H2O}",
        r"\text{漢}",
        "x+" * 400,
    ],
)
def test_unsupported_formula_falls_back_to_source_text(latex):
    presentation = _export(_slide(1, "formula_walkthrough", formula_latex=latex))
    slide = presentation.slides[0]

    assert not _pictures(slide)
    assert latex.strip() in _texts(slide)
    assert latex.strip() in _notes(slide)


def test_vietnamese_formula_renders():
    assert render_formula(r"\text{Lực} = m \cdot a", "#000000")


def test_control_characters_do_not_break_the_file():
    bad = "a\x00b\x0bc\x1fd\uffff"
    presentation = _export(
        _slide(
            1,
            "code_walkthrough",
            title=f"T {bad}",
            bullets=[bad],
            code_block=f"x\r\n\ty{bad}",
            callout=bad,
            speaker_notes=bad,
            source_citations=[bad],
            image_hint=bad,
        )
    )
    slide = presentation.slides[0]
    assert slide.shapes.title.text == "T abcd"
    assert _notes(slide) == "abcd"
    assert "x\n    yabcd" in _texts(slide)


def test_long_text_shrinks_instead_of_overflowing():
    assert fit_font_size(["ngắn"], 8, 4, 24, 12) == (24, 1.0)
    size, scale = fit_font_size(["chữ " * 100] * 3, 8, 4, 24, 12)
    assert 12 <= size < 24 and scale == 1.0
    size, scale = fit_font_size(["chữ " * 500] * 8, 8, 4, 24, 12)
    assert size == 12 and scale < 1

    presentation = _export(_slide(1, bullets=["chữ " * 500] * 8))
    body = next(
        s for s in presentation.slides[0].shapes if s.has_text_frame and "chữ" in s.text
    )
    autofit = body.text_frame._txBody.bodyPr.find(qn("a:normAutofit"))
    assert body.text_frame.word_wrap
    assert int(autofit.get("fontScale")) < 100000


async def _lecture(
    db: AsyncSession, user: User, *slides: SlideSpec, title: str = "Bài giảng"
) -> Lecture:
    lecture = Lecture(
        user_id=user.id,
        title=title,
        deck_json=_deck(*slides).model_dump(mode="json") if slides else None,
    )
    db.add(lecture)
    await db.commit()
    return lecture


def _url(lecture_id: uuid.UUID) -> str:
    return f"/api/v1/lectures/{lecture_id}/export.pptx"


async def test_download_with_vietnamese_name_and_stored_images(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers
):
    key = f"tests/{uuid.uuid4()}.png"
    await get_private_storage().upload_bytes(key, _image(), "image/png")
    title = 'Đạo hàm 1/2 "ôn"\r\nX-Evil: 1\x01'
    lecture = await _lecture(
        db_session,
        normal_user,
        _slide(1, "image_split", image_key=key),
        _slide(2, "image_split", image_key="tests/khong-co.png"),
        title=title,
    )

    response = await client.get(_url(lecture.id), headers=user_headers)

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == PPTX_TYPE
    expected = "Đạo hàm 1-2 -ôn- X-Evil- 1"
    assert response.headers["content-disposition"] == (
        'attachment; filename="Dao ham 1-2 -on- X-Evil- 1.pptx"; '
        f"filename*=UTF-8''{quote(expected, safe='')}.pptx"
    )
    assert "x-evil" not in response.headers
    with_image, missing = Presentation(io.BytesIO(response.content)).slides
    assert len(_pictures(with_image)) == 1
    assert not _pictures(missing) and len(_frames(missing)) == 1


async def test_name_without_latin_letters_gets_default_fallback(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers
):
    lecture = await _lecture(db_session, normal_user, _slide(), title="数学")

    response = await client.get(_url(lecture.id), headers=user_headers)

    assert 'filename="bai-giang.pptx"' in response.headers["content-disposition"]


async def test_lecture_without_deck_is_not_ready(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers
):
    lecture = await _lecture(db_session, normal_user)

    response = await client.get(_url(lecture.id), headers=user_headers)

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "not_ready"


async def test_only_owner_or_admin_can_download(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    admin_user: User,
):
    other = User(
        email=f"{uuid.uuid4()}@example.com", hashed_password="x", credit_balance=0
    )
    db_session.add(other)
    lecture = await _lecture(db_session, normal_user, _slide())

    assert (await client.get(_url(lecture.id))).status_code == 401
    stranger = await client.get(_url(lecture.id), headers=auth_headers(other))
    assert stranger.status_code == 404
    admin = await client.get(_url(lecture.id), headers=auth_headers(admin_user))
    assert admin.status_code == 200
