"""Xuất bộ slide thành file PowerPoint 16:9 để giáo viên đứng lớp khi không có mạng."""

import io
import math
import re
import textwrap
from copy import deepcopy
from typing import NamedTuple

from lxml import etree
from PIL import Image, ImageOps
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import CONTENT_TYPE, RELATIONSHIP_TYPE
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.parts.slide import SlideLayoutPart
from pptx.util import Emu, Inches, Pt

from app.media.element_outline import (
    ElementOutline,
    OutlineLine,
    outline_element,
    plain_inline_math,
    plain_math,
)
from app.media.formula_image import DPI, render_formula
from app.media.slide_spec import SlideDeckSpec, SlideSpec, ThemeTokens, visible_elements

# Chỉ dùng font có sẵn trên mọi máy phòng học.
FONT = "Arial"
MONO_FONT = "Courier New"

SLIDE_WIDTH = 13.333
SLIDE_HEIGHT = 7.5
MARGIN = 0.6
CONTENT_WIDTH = SLIDE_WIDTH - 2 * MARGIN
CONTENT_BOTTOM = 6.75
GAP = 0.25

_TEXT_FIELDS = (
    "title",
    "subtitle",
    "bullets",
    "left_column",
    "right_column",
    "formula_latex",
    "code_block",
    "callout",
    "image_prompt",
    "image_hint",
    "speaker_notes",
    "source_citations",
)
# Ký tự không được phép có trong XML 1.0; để lại thì file không mở được.
_INVALID_XML = re.compile("[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


class Box(NamedTuple):
    """Vùng chữ nhật trên slide, đơn vị inch."""

    x: float
    y: float
    w: float
    h: float

    def emu(self) -> tuple[Emu, Emu, Emu, Emu]:
        return Inches(self.x), Inches(self.y), Inches(self.w), Inches(self.h)

    def inset(self, pad: float) -> "Box":
        return Box(self.x + pad, self.y + pad, self.w - 2 * pad, self.h - 2 * pad)


def _clean(value):
    if isinstance(value, str):
        return _INVALID_XML.sub("", value.replace("\r\n", "\n").replace("\r", "\n"))
    if isinstance(value, list):
        return [_clean(item) for item in value]
    return value


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _rgb(color: str, fallback: str = "808080") -> RGBColor:
    code = color.strip().lstrip("#")
    return RGBColor.from_string(code if re.fullmatch("[0-9A-Fa-f]{6}", code) else fallback)


def fit_font_size(
    paragraphs: list[str],
    width: float,
    height: float,
    max_size: int,
    min_size: int,
    char_ratio: float = 0.5,
) -> tuple[int, float]:
    """Ước lượng cỡ chữ (pt) để các đoạn nằm gọn trong khung width x height (inch).

    Trả về (cỡ chữ, tỷ lệ co thêm). Tỷ lệ < 1 khi cỡ tối thiểu vẫn chưa vừa.
    """
    needed = 0.0
    for size in range(max_size, min_size - 1, -1):
        per_line = max(1, int(width * 72 / (size * char_ratio)))
        lines = sum(
            max(1, len(textwrap.wrap(line, per_line, drop_whitespace=False)))
            for paragraph in paragraphs
            for line in paragraph.split("\n")
        )
        needed = (lines * size * 1.2 + len(paragraphs) * size * 0.3) / 72
        if needed <= height:
            return size, 1.0
    return min_size, max(0.25, height / needed)


def _add_text(
    slide,
    box: Box,
    paragraphs: list[str],
    *,
    color: str,
    max_size: int,
    min_size: int = 12,
    bullet_color: str | None = None,
    font: str = FONT,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    shape=None,
):
    """Ghi các đoạn chữ vào `shape` (placeholder) hoặc vào một text box mới."""
    if shape is None:
        shape = slide.shapes.add_textbox(*box.emu())
    else:
        shape.left, shape.top, shape.width, shape.height = box.emu()
    frame = shape.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Inches(0.08)
    frame.margin_top = frame.margin_bottom = Inches(0.04)

    indent = 0.3 if bullet_color else 0.0
    size, scale = fit_font_size(
        paragraphs,
        box.w - 0.16 - indent,
        box.h - 0.08,
        max_size,
        min_size,
        0.6 if font == MONO_FONT else 0.5,
    )
    frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    if scale < 1:
        frame._txBody.bodyPr.find(qn("a:normAutofit")).set("fontScale", str(int(scale * 100000)))

    for index, text in enumerate(paragraphs):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        run = paragraph.add_run()
        run.text = text
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = _rgb(color)
        if bullet_color:
            paragraph.space_after = Pt(size * 0.3)
            _set_bullet(paragraph, bullet_color)
    return shape


def _set_bullet(paragraph, color: str) -> None:
    properties = paragraph._p.get_or_add_pPr()
    properties.set("marL", str(Inches(0.3)))
    properties.set("indent", str(-Inches(0.3)))
    bullet_color = etree.SubElement(properties, qn("a:buClr"))
    etree.SubElement(bullet_color, qn("a:srgbClr"), val=str(_rgb(color)))
    etree.SubElement(properties, qn("a:buFont"), typeface=FONT)
    etree.SubElement(properties, qn("a:buChar"), char="•")


def _add_rect(slide, box: Box, fill: str, line: str | None = None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *box.emu())
    # Bỏ kiểu mặc định của python-pptx: nó đổ bóng cho mọi hình khối.
    shape._element.remove(shape._element.find(qn("p:style")))
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(fill)
    if line:
        shape.line.color.rgb = _rgb(line)
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    return shape


def _fit_picture(data: bytes, box: Box, max_zoom: float | None = None) -> Box:
    """Vùng ảnh nằm gọn giữa khung, giữ tỷ lệ. max_zoom: không phóng quá cỡ gốc (công thức)."""
    with Image.open(io.BytesIO(data)) as image:
        width, height = image.size
    scale = min(box.w / width, box.h / height)
    if max_zoom:
        scale = min(scale, max_zoom / DPI)
    w, h = width * scale, height * scale
    return Box(box.x + (box.w - w) / 2, box.y + (box.h - h) / 2, w, h)


def _add_picture(slide, data: bytes, target: Box, description: str) -> None:
    picture = slide.shapes.add_picture(io.BytesIO(data), *target.emu())
    picture._element.nvPicPr.cNvPr.set("descr", description)


def _usable_image(data: bytes | None) -> bytes | None:
    """Đổi ảnh về dạng PowerPoint đọc được (không nhận WebP). Ảnh hỏng thì coi như không có."""
    if not data:
        return None
    try:
        with Image.open(io.BytesIO(data)) as image:
            upright = image.getexif().get(0x0112, 1) == 1
            if image.format in ("PNG", "JPEG") and upright:
                image.load()  # ảnh cụt chỉ lộ ra khi giải mã
                return data
            converted = ImageOps.exif_transpose(image).convert("RGBA")
        buffer = io.BytesIO()
        converted.save(buffer, format="PNG")
        return buffer.getvalue()
    except Exception:
        return None


# --- Khung file: kích thước, màu theo theme, layout cho khung chờ hình ---


def _new_presentation(theme: ThemeTokens):
    presentation = Presentation()
    old_width = presentation.slide_width
    presentation.slide_width = Inches(SLIDE_WIDTH)
    presentation.slide_height = Inches(SLIDE_HEIGHT)
    master = presentation.slide_master
    # Mẫu gốc là 4:3; kéo giãn để slide giáo viên tự thêm sau này cũng đúng khổ 16:9.
    ratio = presentation.slide_width / old_width
    for part in (master, *master.slide_layouts):
        for element in part._element.iter(qn("a:off"), qn("a:ext")):
            for name in ("x", "cx"):
                if element.get(name) is not None:
                    element.set(name, str(int(int(element.get(name)) * ratio)))
    _apply_theme(master, theme)
    return presentation


def _apply_theme(master, theme: ThemeTokens) -> None:
    """Ghi màu và font vào theme của file, để cả chữ giáo viên gõ thêm cũng đọc được."""
    theme_part = master.part.part_related_by(RELATIONSHIP_TYPE.THEME)
    root = etree.fromstring(theme_part.blob)
    colors = {
        "dk1": theme.text_color,
        "lt1": theme.background_color,
        "dk2": theme.text_color,
        "lt2": theme.surface_color,
        "accent1": theme.primary_color,
        "accent2": theme.accent_color,
    }
    scheme = root.find(f".//{qn('a:clrScheme')}")
    for name, color in colors.items():
        element = scheme.find(qn(f"a:{name}"))
        for child in list(element):
            element.remove(child)
        etree.SubElement(element, qn("a:srgbClr"), val=str(_rgb(color)))
    for tag in ("a:majorFont", "a:minorFont"):
        root.find(f".//{qn(tag)}").find(qn("a:latin")).set("typeface", FONT)
    theme_part._blob = etree.tostring(root)

    master.background.fill.solid()
    master.background.fill.fore_color.rgb = _rgb(theme.background_color)


def _picture_layout(presentation, prompt: str, muted_color: str):
    """Tạo layout có ô giữ chỗ hình mang lời gợi ý riêng.

    Lời gợi ý của ô trống phải nằm ở layout: viết vào slide thì nó thành chữ thật, chiếu lên lớp.
    """
    master = presentation.slide_master
    template = presentation.slide_layouts.get_by_name("Picture with Caption")
    number = len(master.slide_layouts) + 1
    part = SlideLayoutPart(
        PackURI(f"/ppt/slideLayouts/slideLayout{number}.xml"),
        CONTENT_TYPE.PML_SLIDE_LAYOUT,
        presentation.part.package,
        deepcopy(template._element),
    )
    part.relate_to(master.part, RELATIONSHIP_TYPE.SLIDE_MASTER)
    relation = master.part.relate_to(part, RELATIONSHIP_TYPE.SLIDE_LAYOUT)
    id_list = master._element.find(qn("p:sldLayoutIdLst"))
    new_id = max(int(item.get("id")) for item in id_list) + 1
    etree.SubElement(id_list, qn("p:sldLayoutId"), id=str(new_id)).set(qn("r:id"), relation)

    layout = part.slide_layout
    layout._element.find(qn("p:cSld")).set("name", f"Khung hình {number}")
    for placeholder in list(layout.placeholders):
        index = placeholder.placeholder_format.idx
        if index == 2:  # ô chú thích của mẫu, không dùng
            placeholder._element.getparent().remove(placeholder._element)
        elif index == 1:
            placeholder._element.find(f".//{qn('p:ph')}").set("hasCustomPrompt", "1")
            frame = placeholder.text_frame
            frame.word_wrap = True
            frame.text = prompt
            frame.paragraphs[0].alignment = PP_ALIGN.CENTER
            font = frame.paragraphs[0].runs[0].font
            font.size = Pt(16)
            font.color.rgb = _rgb(muted_color)
    return layout


# --- Nội dung từng slide ---


def _columns(box: Box, count: int) -> list[Box]:
    width = (box.w - GAP * (count - 1)) / count
    return [Box(box.x + i * (width + GAP), box.y, width, box.h) for i in range(count)]


def _split_rows(box: Box, top_share: float) -> tuple[Box, Box]:
    top = (box.h - GAP) * top_share
    return (
        Box(box.x, box.y, box.w, top),
        Box(box.x, box.y + top + GAP, box.w, box.h - GAP - top),
    )


def _add_bullets(slide, box: Box, items: list[str], theme: ThemeTokens) -> None:
    if items:
        _add_text(
            slide,
            box,
            [_one_line(item) for item in items],
            color=theme.text_color,
            bullet_color=theme.primary_color,
            max_size=24,
        )


def _add_cards(slide, box: Box, items: list[str], theme: ThemeTokens) -> None:
    """Lưới thẻ chữ cân đối, hàng cuối thiếu thẻ thì canh giữa."""
    per_row = len(items) if len(items) <= 3 else min(4, math.ceil(len(items) / 2))
    rows = math.ceil(len(items) / per_row)
    height = min(3.0, (box.h - GAP * (rows - 1)) / rows)
    width = (box.w - GAP * (per_row - 1)) / per_row
    top = box.y + (box.h - rows * height - GAP * (rows - 1)) / 2
    for row in range(rows):
        chunk = items[row * per_row : (row + 1) * per_row]
        left = box.x + (box.w - len(chunk) * width - GAP * (len(chunk) - 1)) / 2
        for column, item in enumerate(chunk):
            card = Box(left + column * (width + GAP), top + row * (height + GAP), width, height)
            _add_rect(slide, card, theme.surface_color, theme.primary_color)
            _add_text(
                slide,
                card.inset(0.08),
                [_one_line(item)],
                color=theme.text_color,
                max_size=22,
                min_size=11,
                align=PP_ALIGN.CENTER,
                anchor=MSO_ANCHOR.MIDDLE,
            )


def _add_formula(slide, box: Box, latex: str, theme: ThemeTokens) -> None:
    _add_rect(slide, box, theme.surface_color, theme.primary_color)
    inner = box.inset(min(0.15, box.w * 0.05, box.h * 0.12))
    png = render_formula(latex, f"#{_rgb(theme.text_color)}")
    if png:
        _add_picture(slide, png, _fit_picture(png, inner, max_zoom=1.2), latex)
    else:
        _add_text(
            slide,
            inner,
            latex.strip().split("\n"),
            color=theme.text_color,
            font=MONO_FONT,
            max_size=22,
            min_size=10,
            anchor=MSO_ANCHOR.MIDDLE,
        )


def _add_code(slide, box: Box, code: str, theme: ThemeTokens) -> None:
    # Nền code của mọi theme đều tối nên chữ luôn sáng.
    _add_rect(slide, box, theme.code_background, theme.primary_color)
    inner = box.inset(min(0.12, box.w * 0.05, box.h * 0.12))
    lines = code.expandtabs(4).strip("\n").split("\n")
    # Ưu tiên cỡ chữ để dòng dài nhất không bị bẻ, vì bẻ dòng làm rối thụt đầu dòng.
    longest = max(len(line) for line in lines) or 1
    unwrapped = int((inner.w - 0.2) * 72 / (longest * 0.6))
    _add_text(
        slide,
        inner,
        lines,
        color="#E2E8F0",
        font=MONO_FONT,
        max_size=max(14, min(20, unwrapped)),
        min_size=10,
    )


def _add_callout(slide, box: Box, text: str, theme: ThemeTokens) -> None:
    _add_rect(slide, box, theme.surface_color)
    _add_rect(slide, Box(box.x, box.y, 0.09, box.h), theme.accent_color)
    _add_text(
        slide,
        Box(box.x + 0.2, box.y + 0.05, box.w - 0.25, box.h - 0.1),
        [_one_line(text)],
        color=theme.text_color,
        max_size=18,
        min_size=11,
        anchor=MSO_ANCHOR.MIDDLE,
    )


def _clean_outline(outline: ElementOutline) -> ElementOutline:
    """Lọc ký tự điều khiển khỏi toàn bộ chữ của khối để file XML luôn hợp lệ."""
    return ElementOutline(
        kind=outline.kind,
        title=_clean(outline.title),
        lines=tuple(
            OutlineLine(
                text=_clean(line.text),
                kind=line.kind,
                label=_clean(line.label),
                inline_math=line.inline_math,
            )
            for line in outline.lines
        ),
        answer=tuple(
            OutlineLine(
                text=_clean(line.text),
                kind=line.kind,
                label=_clean(line.label),
                inline_math=line.inline_math,
            )
            for line in outline.answer
        ),
    )


def _format_outline_line(line: OutlineLine) -> str:
    content = (
        plain_math(line.text)
        if line.kind == "formula"
        else plain_inline_math(line.text, enabled=line.inline_math)
    )
    return f"{line.label}: {content}" if line.label else content


def _outline_weight(outline: ElementOutline) -> int:
    """Ước lượng độ cao tương đối của một khối dựa theo lượng chữ."""
    weight = 1 if outline.title else 0
    for line in outline.lines:
        if line.kind == "code":
            weight += max(2, min(10, line.text.count("\n") + 1))
        elif line.kind == "formula":
            weight += 2
        else:
            weight += max(1, (len(line.label) + len(line.text)) // 55 + 1)
    return max(2, weight)


def _element_notes(outlines: list[ElementOutline]) -> list[str]:
    """Gom LaTeX gốc của công thức và đáp án trắc nghiệm vào phần Notes."""
    notes: list[str] = []
    for outline in outlines:
        for line in outline.lines:
            if line.kind == "formula" and line.text.strip():
                notes.append(f"Công thức: {line.text.strip()}")
        if outline.answer:
            answer_lines = [
                plain_inline_math(line.text, enabled=line.inline_math).strip()
                for line in outline.answer
                if line.text.strip()
            ]
            if answer_lines:
                notes.append("\n".join(answer_lines))
    return notes


def _add_element(slide, box: Box, outline: ElementOutline, theme: ThemeTokens) -> None:
    """Vẽ một khối chuyên môn trong khung surface với tiêu đề màu primary."""
    _add_rect(slide, box, theme.surface_color, theme.primary_color)
    inner = box.inset(min(0.12, box.w * 0.05, box.h * 0.08))
    body_box = inner

    if outline.title:
        if outline.lines:
            title_h = min(0.36, inner.h * 0.28)
            gap = min(0.06, (inner.h - title_h) * 0.15)
            _add_text(
                slide,
                Box(inner.x, inner.y, inner.w, title_h),
                [_one_line(outline.title)],
                color=theme.primary_color,
                max_size=16,
                min_size=9,
                bold=True,
            )
            body_box = Box(inner.x, inner.y + title_h + gap, inner.w, inner.h - title_h - gap)
        else:
            _add_text(
                slide,
                inner,
                [_one_line(outline.title)],
                color=theme.primary_color,
                max_size=16,
                min_size=9,
                bold=True,
            )
            return

    if not outline.lines:
        return

    # Công thức chính của formula_legend vẽ bằng _add_formula.
    if outline.kind == "formula_legend":
        main_formula = next((line for line in outline.lines if line.kind == "formula"), None)
        rest = [line for line in outline.lines if line is not main_formula]
        if main_formula and rest:
            formula_h = min(1.3, body_box.h * 0.48)
            gap = min(0.08, (body_box.h - formula_h) * 0.2)
            _add_formula(
                slide,
                Box(body_box.x, body_box.y, body_box.w, formula_h),
                main_formula.text,
                theme,
            )
            rest_box = Box(
                body_box.x,
                body_box.y + formula_h + gap,
                body_box.w,
                body_box.h - formula_h - gap,
            )
            _add_text(
                slide,
                rest_box,
                [_format_outline_line(line) for line in rest],
                color=theme.text_color,
                max_size=16,
                min_size=8,
            )
        elif main_formula:
            _add_formula(slide, body_box, main_formula.text, theme)
        return

    # Khối có đoạn code dùng _add_code.
    if any(line.kind == "code" for line in outline.lines):
        weights = [
            max(2, min(10, line.text.count("\n") + 1)) if line.kind == "code" else 1
            for line in outline.lines
        ]
        n = len(outline.lines)
        gap = min(0.08, body_box.h * 0.04) if n > 1 else 0.0
        usable_h = body_box.h - gap * (n - 1)
        total_w = sum(weights)
        cur_y = body_box.y
        for line, weight in zip(outline.lines, weights, strict=True):
            h = usable_h * (weight / total_w)
            part = Box(body_box.x, cur_y, body_box.w, h)
            if line.kind == "code":
                if line.label and outline.kind != "code_spotlight":
                    label_h = min(0.24, h * 0.3)
                    label_gap = min(0.04, (h - label_h) * 0.15)
                    _add_text(
                        slide,
                        Box(part.x, part.y, part.w, label_h),
                        [_one_line(line.label)],
                        color=theme.accent_color,
                        max_size=13,
                        min_size=8,
                        bold=True,
                    )
                    _add_code(
                        slide,
                        Box(part.x, part.y + label_h + label_gap, part.w, h - label_h - label_gap),
                        line.text,
                        theme,
                    )
                else:
                    _add_code(slide, part, line.text, theme)
            else:
                _add_text(
                    slide,
                    part,
                    [_format_outline_line(line)],
                    color=theme.text_color,
                    max_size=15,
                    min_size=8,
                )
            cur_y += h + gap
        return

    paragraphs = [_format_outline_line(line) for line in outline.lines]
    _add_text(
        slide,
        body_box,
        paragraphs,
        color=theme.text_color,
        max_size=18,
        min_size=8,
    )


def _add_body(
    slide,
    box: Box,
    spec: SlideSpec,
    theme: ThemeTokens,
    outlines: list[ElementOutline] | None = None,
) -> None:
    """Xếp mọi nội dung chữ của slide vào vùng `box`; trường nào có thì hiện, không bỏ sót."""
    outlines = outlines or []
    if spec.callout:
        height = min(0.95, box.h * 0.3)
        callout = Box(box.x, box.y + box.h - height, box.w, height)
        _add_callout(slide, callout, spec.callout, theme)
        box = Box(box.x, box.y, box.w, box.h - height - GAP)

    columns = [spec.left_column, spec.right_column]
    items = spec.bullets
    if spec.layout != "two_column":
        items = [*spec.bullets, *spec.left_column, *spec.right_column]
        columns = []
    elif not any(columns):
        half = math.ceil(len(items) / 2)
        columns, items = [items[:half], items[half:]], []

    if spec.formula_latex and spec.formula_latex.strip():
        rest = None
        if items or any(columns) or spec.code_block or outlines:
            top = min(1.8, box.h * 0.42)
            rest = Box(box.x, box.y + top + GAP, box.w, box.h - top - GAP)
            box = Box(box.x, box.y, box.w, top)
        else:
            box = Box(box.x, box.y, box.w, min(box.h, 3.0))
        _add_formula(slide, box, spec.formula_latex, theme)
        if rest is None:
            return
        box = rest

    if spec.code_block and spec.code_block.strip():
        if items or any(columns) or outlines:
            # Đặt cạnh nhau chỉ khi code dòng ngắn, không thì chữ code bị thu quá nhỏ.
            if box.w > 9 and max(map(len, spec.code_block.splitlines())) <= 48:
                width = box.w * 0.34
                text_box = Box(box.x, box.y, width, box.h)
                code_box = Box(box.x + width + GAP, box.y, box.w - width - GAP, box.h)
            else:
                text_box, code_box = _split_rows(box, 0.34)
            _add_code(slide, code_box, spec.code_block, theme)
            box = text_box
        else:
            _add_code(slide, box, spec.code_block, theme)
            return

    if outlines:
        has_more = bool(items or any(columns))
        if has_more:
            elem_weight = sum(_outline_weight(o) for o in outlines)
            text_weight = sum(
                max(1, len(item) // 55 + 1)
                for item in (*items, *spec.left_column, *spec.right_column)
            )
            share = min(0.75, max(0.35, elem_weight / max(1, elem_weight + text_weight)))
            gap = min(GAP, box.h * 0.06)
            elem_h = (box.h - gap) * share
            elem_box = Box(box.x, box.y, box.w, elem_h)
            box = Box(box.x, box.y + elem_h + gap, box.w, box.h - elem_h - gap)
        else:
            elem_box = box

        n = len(outlines)
        gap = min(0.14, elem_box.h * 0.04) if n > 1 else 0.0
        usable_h = elem_box.h - gap * (n - 1)
        weights = [_outline_weight(o) for o in outlines]
        total_w = sum(weights)
        cur_y = elem_box.y
        for outline, weight in zip(outlines, weights, strict=True):
            h = usable_h * (weight / total_w)
            _add_element(slide, Box(elem_box.x, cur_y, elem_box.w, h), outline, theme)
            cur_y += h + gap
        if not has_more:
            return

    if any(columns):
        if items:
            top_box, box = _split_rows(box, 0.3)
            _add_bullets(slide, top_box, items, theme)
        for column_box, column in zip(_columns(box, 2), columns, strict=True):
            _add_rect(slide, column_box, theme.surface_color)
            _add_bullets(slide, column_box.inset(0.12), column, theme)
    else:
        _add_bullets(slide, box, items, theme)


def _add_visual_focus(
    slide, box: Box, spec: SlideSpec, image: bytes | None, theme: ThemeTokens
) -> None:
    """Hình lớn ở giữa và thẻ chú thích bên dưới; chưa có hình thì cả vùng dành cho thẻ."""
    items = [*spec.bullets, *spec.left_column, *spec.right_column]
    if spec.callout:
        height = 0.8
        callout = Box(box.x, box.y + box.h - height, box.w, height)
        _add_callout(slide, callout, spec.callout, theme)
        box = Box(box.x, box.y, box.w, box.h - height - GAP)
    if image:
        picture_box = box
        if items:
            picture_box, box = _split_rows(box, 0.68 if len(items) <= 4 else 0.5)
        _add_image(slide, picture_box, spec, image)
    if items:
        _add_cards(slide, box, items, theme)


def _add_image(slide, box: Box, spec: SlideSpec, image: bytes) -> None:
    description = _one_line(spec.image_hint or spec.title)
    if spec.image_source != "drawn":
        _add_picture(slide, image, _fit_picture(image, box), description)
        return
    # Hình vẽ từ thông số có nét đen, cần thẻ trắng để đọc được trên theme tối.
    target = _fit_picture(image, box.inset(0.12))
    _add_rect(slide, target.inset(-0.12), "#FFFFFF")
    _add_picture(slide, image, target, description)


def _add_footer(slide, spec: SlideSpec, theme: ThemeTokens) -> None:
    citations = "; ".join(_one_line(item) for item in spec.source_citations if item.strip())
    if citations:
        _add_text(
            slide,
            Box(MARGIN, 6.88, 11.1, 0.45),
            [textwrap.shorten(f"Nguồn: {citations}", 240, placeholder="…")],
            color=theme.muted_text_color,
            max_size=12,
            min_size=9,
            anchor=MSO_ANCHOR.MIDDLE,
        )
    box = slide.shapes.add_textbox(*Box(11.9, 6.9, 0.85, 0.4).emu())
    paragraph = box.text_frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.RIGHT
    paragraph.font.size = Pt(12)
    paragraph.font.color.rgb = _rgb(theme.muted_text_color)
    # Trường số trang thật: thêm hay bớt slide trong PowerPoint thì số tự đổi.
    field = etree.SubElement(
        paragraph._p, qn("a:fld"), id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}", type="slidenum"
    )
    etree.SubElement(field, qn("a:rPr"), lang="vi-VN", sz="1200").append(
        deepcopy(paragraph._p.pPr.find(qn("a:defRPr")).find(qn("a:solidFill")))
    )
    etree.SubElement(field, qn("a:t")).text = str(spec.slide_number)


def _add_slide(presentation, spec: SlideSpec, image: bytes | None, theme: ThemeTokens) -> None:
    is_title = spec.layout == "title"
    outlines = [_clean_outline(outline_element(el)) for el in visible_elements(spec)]
    has_text = bool(
        spec.bullets
        or spec.left_column
        or spec.right_column
        or spec.formula_latex
        or spec.code_block
        or spec.callout
        or outlines
    )
    # visual_focus chưa có hình thì dàn thẻ chữ, không chừa khung trống.
    wants_frame = spec.layout != "visual_focus" and (
        spec.layout == "image_split" or bool(spec.image_hint or spec.image_prompt)
    )
    placeholder_frame = image is None and wants_frame

    if placeholder_frame:
        prompt = _one_line(spec.image_hint or "") or "Bấm vào biểu tượng để chèn hình"
        layout = _picture_layout(presentation, prompt[:300], theme.muted_text_color)
    else:
        layout = presentation.slide_layouts.get_by_name("Title Slide" if is_title else "Title Only")
    slide = presentation.slides.add_slide(layout)
    placeholders = {item.placeholder_format.idx: item for item in slide.placeholders}

    _add_rect(slide, Box(0, 0, SLIDE_WIDTH, 0.12), theme.primary_color)

    # visual_focus đặt hình giữa slide, trừ khi còn công thức hoặc code phải chia chỗ.
    centered = spec.layout == "visual_focus" and not (spec.formula_latex or spec.code_block)
    side_image = not centered and (image is not None or placeholder_frame)
    width = 7.3 if side_image else CONTENT_WIDTH
    title = _one_line(spec.title) or " "
    subtitle = _one_line(spec.subtitle or "")

    if is_title:
        align = PP_ALIGN.LEFT if side_image else PP_ALIGN.CENTER
        title_box = Box(MARGIN, 1.2 if has_text else 1.7, width, 2.2)
        _add_text(
            slide,
            title_box,
            [title],
            color=theme.text_color,
            max_size=44,
            min_size=24,
            bold=True,
            align=align,
            anchor=MSO_ANCHOR.BOTTOM,
            shape=placeholders[0],
        )
        top = title_box.y + title_box.h + GAP
        if subtitle:
            _add_text(
                slide,
                Box(MARGIN, top, width, 0.9),
                [subtitle],
                color=theme.accent_color,
                max_size=24,
                min_size=14,
                align=align,
                # Ở layout khung hình, ô số 1 là ô giữ chỗ hình chứ không phải phụ đề.
                shape=None if placeholder_frame else placeholders[1],
            )
            top += 0.9 + GAP
    else:
        _add_text(
            slide,
            Box(MARGIN, 0.3, CONTENT_WIDTH, 1.05),
            [title],
            color=theme.text_color,
            max_size=32,
            min_size=20,
            bold=True,
            anchor=MSO_ANCHOR.BOTTOM,
            shape=placeholders[0],
        )
        top = 1.6
        if subtitle:
            _add_text(
                slide,
                Box(MARGIN, 1.4, CONTENT_WIDTH, 0.55),
                [subtitle],
                color=theme.muted_text_color,
                max_size=18,
                min_size=12,
            )
            top = 2.1

    content = Box(MARGIN, top, width, CONTENT_BOTTOM - top)
    if centered:
        _add_visual_focus(slide, content, spec, image, theme)
    elif has_text:
        _add_body(slide, content, spec, theme, outlines)

    if side_image:
        side_top = 1.2 if is_title else top
        side = Box(8.15, side_top, 4.58, CONTENT_BOTTOM - side_top)
        if image:
            _add_image(slide, side, spec, image)
        else:
            frame = placeholders[1]
            frame.left, frame.top, frame.width, frame.height = side.emu()

    # Ô phụ đề không dùng tới sẽ hiện "Click to add text" khi soạn, nên xóa đi.
    if is_title and not placeholder_frame and not subtitle:
        placeholders[1]._element.getparent().remove(placeholders[1]._element)

    _add_footer(slide, spec, theme)

    notes = [spec.speaker_notes.strip()]
    if spec.formula_latex and spec.formula_latex.strip():
        notes.append(f"Công thức: {spec.formula_latex.strip()}")
    notes.extend(_element_notes(outlines))
    text = "\n\n".join(part for part in notes if part)
    if text:
        slide.notes_slide.notes_text_frame.text = text


class PPTXExporter:
    def export(self, deck: SlideDeckSpec, slide_images: dict[int, bytes] | None = None) -> bytes:
        """Trả về nội dung file .pptx. slide_images: số thứ tự slide -> ảnh của slide đó."""
        presentation = _new_presentation(deck.theme)
        presentation.core_properties.title = _one_line(_clean(deck.deck_title))[:255]
        presentation.core_properties.author = ""
        for slide in deck.slides:
            spec = slide.model_copy(
                update={name: _clean(getattr(slide, name)) for name in _TEXT_FIELDS}
            )
            image = _usable_image((slide_images or {}).get(slide.slide_number))
            _add_slide(presentation, spec, image, deck.theme)
        buffer = io.BytesIO()
        presentation.save(buffer)
        return buffer.getvalue()
