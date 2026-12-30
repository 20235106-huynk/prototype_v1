"""Tách lời giải dài sang nhiều slide để chữ không bị thu quá nhỏ."""

from uuid import uuid4

from app.media.slide_spec import SlideSpec, StepDerivationElement, visible_elements

# Đo trên khung slide thật: mỗi bước tính 1, mỗi ý, dòng ghi nhớ và hình tính 0.5.
# Tới 4 thì chữ gần như giữ nguyên cỡ, quá 4.5 thì phải thu còn dưới 3/4.
PAGE_LOAD = 4.0
SPLIT_LOAD = 4.5
FORMULA_LOAD = 1.5
MIN_STEPS = 3

_IMAGE_FIELDS = (
    "image_prompt",
    "image_hint",
    "image_key",
    "image_source",
    "visual_element_id",
    "figure",
    "image_url",
)
_NEXT_PAGE_NOTE = "Xem ghi chú ở slide đầu của lời giải này."


def split_long_solutions(slides: list[SlideSpec], room: int) -> list[SlideSpec]:
    """Tách các lời giải quá dài, tổng số slide không vượt `room`. Không đổi một chữ nào của bài giải."""
    result: list[SlideSpec] = []
    spare = room - len(slides)
    for slide in slides:
        pages = _split(slide)
        if len(pages) - 1 > spare:
            pages = [slide]
        spare -= len(pages) - 1
        result += pages
    return result


def _split(slide: SlideSpec) -> list[SlideSpec]:
    elements = visible_elements(slide)
    if len(elements) != 1 or slide.code_block or slide.teacher_edited:
        return [slide]
    solution = elements[0]
    if not isinstance(solution, StepDerivationElement) or len(solution.steps) < MIN_STEPS:
        return [slide]

    # Công thức chính đứng ở trang đầu; hình, các ý và dòng ghi nhớ chốt lại ở trang cuối.
    has_image = any(getattr(slide, name) for name in _IMAGE_FIELDS)
    head = FORMULA_LOAD if slide.formula_latex else 0.0
    tail = 0.5 * (len(slide.bullets) + bool(slide.callout) + has_image)
    if head + len(solution.steps) + tail <= SPLIT_LOAD:
        return [slide]
    sizes = _page_sizes(len(solution.steps), int(PAGE_LOAD - head), max(0, int(PAGE_LOAD - tail)))

    # Ghi rõ số bước, vì slide sau tự đánh số lại từ 1.
    steps = [
        step if (step.label or "").strip() else step.model_copy(update={"label": f"Bước {number}"})
        for number, step in enumerate(solution.steps, start=1)
    ]
    pages: list[SlideSpec] = []
    start = 0
    for index, size in enumerate(sizes):
        first, last = index == 0, index == len(sizes) - 1
        suffix = f" ({index + 1}/{len(sizes)})"
        part = solution.model_copy(
            update={"steps": steps[start : start + size]} | ({} if first else {"title": None})
        )
        start += size
        changes: dict = {
            "title": slide.title[: 160 - len(suffix)] + suffix,
            "elements": [part] if size else [],
        }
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
