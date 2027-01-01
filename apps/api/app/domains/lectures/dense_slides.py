"""Tách slide quá nhiều nội dung sang nhiều slide để chữ không bị thu quá nhỏ."""

from math import ceil
from uuid import uuid4

from app.media.element_outline import OutlineLine, outline_element
from app.media.slide_spec import (
    PitfallAlertElement,
    SlideElement,
    SlideSpec,
    StepDerivationElement,
    visible_elements,
)

# Đo trên khung slide thật: mỗi bước tính 1, mỗi ý một dòng, dòng ghi nhớ và hình tính 0.5.
# Tới 4 thì chữ gần như giữ nguyên cỡ, quá 4.5 thì phải thu còn dưới 3/4.
PAGE_LOAD = 4.0
SPLIT_LOAD = 4.5
FORMULA_LOAD = 1.5
# Slide có khối khác ngoài lời giải: tới 6 thì chữ còn từ 85% cỡ gốc, quá 6.5 thì nhỏ hơn mức dễ đọc.
MIXED_PAGE_LOAD = 6.0
MIXED_SPLIT_LOAD = 6.5
MIN_STEPS = 3
# Khung, lề và tiêu đề của một khối; một dòng chữ trong khối; dòng xuống hàng; một dòng code.
CARD_LOAD = 0.9
LINE_LOAD = 0.45
WRAPPED_LINE_LOAD = 0.35
CODE_LINE_LOAD = 0.3
# Số ký tự trên một dòng khi chữ chiếm cả khung; đứng cạnh hình thì còn khoảng một nửa.
LINE_CHARS = 115
LINE_CHARS_BESIDE_IMAGE = 55
# Ý ngắn hơn mức này thì trùng chữ có thể chỉ là tình cờ.
MIN_REPEATED_CHARS = 12

_IMAGE_FIELDS = (
    "image_prompt",
    "image_hint",
    "image_key",
    "image_source",
    "visual_element_id",
    "figure",
    "image_url",
)
_NEXT_PAGE_NOTE = "Xem ghi chú ở slide đầu của phần này."


def split_dense_slides(slides: list[SlideSpec], room: int) -> list[SlideSpec]:
    """Tách các slide quá đầy, tổng số slide không vượt `room`.

    Không đổi một chữ nào; chỉ bỏ công thức và ý mà khối trên cùng slide đã ghi y hệt.
    """
    result: list[SlideSpec] = []
    spare = room - len(slides)
    for slide in slides:
        slide = _without_repeats(slide)
        pages = _split(slide)
        if len(pages) - 1 > spare:
            pages = [slide]
        spare -= len(pages) - 1
        result += pages
    return result


def _split(slide: SlideSpec) -> list[SlideSpec]:
    elements = visible_elements(slide)
    if not _is_dense(slide):
        return [slide]
    if not _is_solution(elements):
        return _build_pages(slide, _pack(slide, elements))

    solution = elements[0]
    if len(solution.steps) < MIN_STEPS:
        return [slide]
    sizes = _page_sizes(
        len(solution.steps),
        int(PAGE_LOAD - _head_load(slide)),
        max(0, int(PAGE_LOAD - _tail_load(slide))),
    )
    steps = _numbered_steps(solution)
    pages: list[list[SlideElement]] = []
    start = 0
    for size in sizes:
        pages.append([_part(solution, steps, start, start + size)] if size else [])
        start += size
    return _build_pages(slide, pages)


def _is_solution(elements: list[SlideElement]) -> bool:
    return len(elements) == 1 and isinstance(elements[0], StepDerivationElement)


def _is_dense(slide: SlideSpec) -> bool:
    elements = visible_elements(slide)
    if not elements or slide.code_block or slide.teacher_edited:
        return False
    return _slide_load(slide) > (SPLIT_LOAD if _is_solution(elements) else MIXED_SPLIT_LOAD)


def _has_image(slide: SlideSpec) -> bool:
    return any(getattr(slide, name) for name in _IMAGE_FIELDS)


def _extra_lines(text: str, per_line: int = LINE_CHARS) -> int:
    return max(0, ceil(len(text) / per_line) - 1)


def _head_load(slide: SlideSpec) -> float:
    return FORMULA_LOAD if slide.formula_latex else 0.0


def _tail_load(slide: SlideSpec) -> float:
    """Phần chốt lại ở trang cuối: các ý, dòng ghi nhớ và hình."""
    has_image = _has_image(slide)
    per_line = LINE_CHARS_BESIDE_IMAGE if has_image else LINE_CHARS
    wrapped = sum(_extra_lines(bullet, per_line) for bullet in slide.bullets)
    count = len(slide.bullets) + bool(slide.callout) + has_image
    # Từ 6 ý trở lên thì danh sách được vẽ bằng cỡ chữ và khoảng cách nhỏ hơn.
    tight = 0.1 * len(slide.bullets) if len(slide.bullets) >= 6 else 0.0
    return 0.5 * count - tight + WRAPPED_LINE_LOAD * wrapped


def _line_load(line: OutlineLine) -> float:
    if line.kind == "formula":
        return 1.0
    if line.kind == "code":
        return CODE_LINE_LOAD * (line.text.count("\n") + 1)
    return LINE_LOAD + WRAPPED_LINE_LOAD * _extra_lines(line.label + line.text)


def _element_load(element: SlideElement) -> float:
    if isinstance(element, StepDerivationElement):
        return float(len(element.steps))
    lines = sum(_line_load(line) for line in outline_element(element).lines)
    # "Sai" và "Đúng" là hai hộp riêng, mỗi hộp có nhãn ở dòng trên.
    boxes = 1.0 if isinstance(element, PitfallAlertElement) else 0.0
    return CARD_LOAD + lines + boxes


def _slide_load(slide: SlideSpec) -> float:
    body = sum(_element_load(element) for element in visible_elements(slide))
    return _head_load(slide) + body + _tail_load(slide)


def _without_repeats(slide: SlideSpec) -> SlideSpec:
    """Slide quá đầy thì bỏ công thức và ý đã nằm nguyên văn trong khối chuyên môn."""
    if not _is_dense(slide):
        return slide
    elements = visible_elements(slide)
    lines = [line for element in elements for line in outline_element(element).lines]
    shown = [_plain(line.text) for line in lines]
    formulas = {_plain(getattr(element, "formula_latex", None) or "") for element in elements}
    changes: dict = {
        "bullets": [
            bullet
            for bullet in slide.bullets
            if len(_plain(bullet)) < MIN_REPEATED_CHARS
            or not any(_plain(bullet) in text for text in shown)
        ]
    }
    if slide.formula_latex and _plain(slide.formula_latex) in formulas:
        changes["formula_latex"] = None
    return slide.model_copy(update=changes)


def _plain(text: str) -> str:
    return "".join(text.split()).casefold().rstrip(".;")


def _numbered_steps(solution: StepDerivationElement) -> list:
    """Ghi rõ số bước, vì slide sau tự đánh số lại từ 1."""
    return [
        step if (step.label or "").strip() else step.model_copy(update={"label": f"Bước {number}"})
        for number, step in enumerate(solution.steps, start=1)
    ]


def _part(solution: StepDerivationElement, steps: list, start: int, end: int) -> SlideElement:
    title = {} if start == 0 else {"title": None}
    return solution.model_copy(update={"steps": steps[start:end]} | title)


def _pack(slide: SlideSpec, elements: list[SlideElement]) -> list[list[SlideElement]]:
    """Xếp lần lượt các khối vào từng trang, đầy thì sang trang. Lời giải được ngắt giữa các bước."""
    pages: list[list[SlideElement]] = [[]]
    load = _head_load(slide)

    def turn_page_if_full(extra: float) -> None:
        nonlocal load
        if load and load + extra > MIXED_PAGE_LOAD:
            pages.append([])
            load = 0.0

    for element in elements:
        if not isinstance(element, StepDerivationElement):
            extra = _element_load(element)
            turn_page_if_full(extra)
            pages[-1].append(element)
            load += extra
            continue
        steps = _numbered_steps(element)
        start = 0
        while start < len(steps):
            turn_page_if_full(min(2, len(steps) - start))  # không để lẻ một bước ở cuối trang
            size = max(1, min(len(steps) - start, int(MIXED_PAGE_LOAD - load)))
            pages[-1].append(_part(element, steps, start, start + size))
            load += size
            start += size
    if tail := _tail_load(slide):
        turn_page_if_full(tail)
    return pages


def _build_pages(slide: SlideSpec, parts: list[list[SlideElement]]) -> list[SlideSpec]:
    """Công thức chính đứng ở trang đầu; hình, các ý và dòng ghi nhớ chốt lại ở trang cuối."""
    if len(parts) == 1:
        return [slide]
    pages: list[SlideSpec] = []
    for index, elements in enumerate(parts):
        first, last = index == 0, index == len(parts) - 1
        suffix = f" ({index + 1}/{len(parts)})"
        changes: dict = {"title": slide.title[: 160 - len(suffix)] + suffix, "elements": elements}
        if not first:
            changes |= {
                "slide_id": str(uuid4()),
                "subtitle": None,
                "formula_latex": None,
                "speaker_notes": _NEXT_PAGE_NOTE if slide.speaker_notes else "",
            }
        if not last:
            changes |= {"bullets": [], "callout": None} | dict.fromkeys(_IMAGE_FIELDS)
            if slide.layout == "image_split":
                changes["layout"] = "formula_walkthrough"
        # Bản sao sâu để hai slide không dùng chung danh sách lỗi hay nguồn.
        pages.append(slide.model_copy(update=changes, deep=True))
    return pages


def _page_sizes(steps: int, first_room: int, last_room: int) -> list[int]:
    """Số bước trên từng trang, chia đều theo chỗ còn trống. Trang cuối có thể chỉ có ý và hình."""
    full = int(PAGE_LOAD)
    rooms = [first_room, last_room]
    while sum(rooms) < steps:
        rooms.insert(1, full)
    sizes = [0] * len(rooms)
    for _ in range(steps):
        roomiest = max(range(len(rooms)), key=lambda i: rooms[i] - sizes[i])
        sizes[roomiest] += 1
    return sizes
