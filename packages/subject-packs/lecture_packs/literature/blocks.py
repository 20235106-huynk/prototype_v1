"""Hai khối slide riêng của gói Ngữ văn: đoạn trích có chú giải và bảng kiểm đánh giá."""

from __future__ import annotations

from typing import Annotated, Any, Literal, Self

from pydantic import Field, StringConstraints, field_validator, model_validator

from app.media.element_outline import ElementOutline, OutlineLine
from app.media.slide_spec import ElementPart, Label, Sentence
from app.ports import BlockModule

NoteText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
ChecklistItem = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class ExcerptNote(ElementPart):
    """Một chú giải gắn với cụm từ trong đoạn trích."""

    target: Label = Field(min_length=1)
    text: NoteText


class AnnotatedExcerptElement(ElementPart):
    """đoạn trích thơ hoặc văn giữ nguyên ngắt dòng, kèm chú giải nghệ thuật bên cạnh"""

    type: Literal["literature.annotated_excerpt"]
    title: Label | None = None
    author: Label | None = None
    lines: list[Sentence] = Field(min_length=1, max_length=16)
    notes: list[ExcerptNote] = Field(default_factory=list, max_length=6)

    @field_validator("lines", mode="before")
    @classmethod
    def _split_single_string(cls, value: Any) -> Any:
        """AI gửi cả đoạn trích thành một chuỗi thì tách theo xuống dòng để giữ dòng thơ."""
        if isinstance(value, str):
            return value.splitlines()
        return value

    @model_validator(mode="after")
    def _has_non_empty_line(self) -> Self:
        if not any(line.strip() for line in self.lines):
            raise ValueError("Đoạn trích phải có ít nhất một dòng có chữ.")
        return self


class ChecklistElement(ElementPart):
    """bảng kiểm tiêu chí tự đánh giá cho bài viết hoặc bài nói"""

    type: Literal["literature.checklist"]
    title: Label | None = None
    items: list[ChecklistItem] = Field(min_length=1, max_length=8)


def _outline_excerpt(element: AnnotatedExcerptElement) -> ElementOutline:
    if element.title and element.author:
        title = f"{element.title} — {element.author}"
    else:
        title = element.title or element.author or ""
    lines = [OutlineLine(line) for line in element.lines]
    for note in element.notes:
        lines.append(OutlineLine(note.text, label=note.target))
    return ElementOutline(kind=element.type, title=title, lines=tuple(lines))


def _outline_checklist(element: ChecklistElement) -> ElementOutline:
    return ElementOutline(
        kind=element.type,
        title=element.title or "Bảng kiểm",
        lines=tuple(OutlineLine(f"☐ {item}") for item in element.items),
    )


EXCERPT_EXAMPLE: dict[str, Any] = {
    "type": "literature.annotated_excerpt",
    "title": "Bài ca mùa gặt",
    "author": "Tác giả mẫu",
    "lines": [
        "Nắng lên vàng óng cánh đồng",
        "Gió đưa hương lúa bềnh bồng sang sông",
    ],
    "notes": [
        {"target": "vàng óng", "text": "Từ láy gợi màu lúa chín"},
    ],
}

CHECKLIST_EXAMPLE: dict[str, Any] = {
    "type": "literature.checklist",
    "title": "Bảng kiểm đoạn văn",
    "items": [
        "Có câu chủ đề nêu rõ nội dung chính",
        "Dẫn chứng trích đúng nguyên văn tài liệu",
    ],
}

BLOCKS: tuple[BlockModule, ...] = (
    BlockModule(
        type="literature.annotated_excerpt",
        model=AnnotatedExcerptElement,
        outline=_outline_excerpt,
        prompt_example=EXCERPT_EXAMPLE,
    ),
    BlockModule(
        type="literature.checklist",
        model=ChecklistElement,
        outline=_outline_checklist,
        prompt_example=CHECKLIST_EXAMPLE,
    ),
)
