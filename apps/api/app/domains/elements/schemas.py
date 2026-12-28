"""Dữ liệu vào và ra của API kho hình /elements và /admin/elements."""

from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domains.elements.models import ElementKind, ElementStatus, VisualElement

MAX_TITLE_LEN = 200
MAX_TAGS = 20
MAX_TAG_LEN = 50


class ElementResponse(BaseModel):
    """Thông tin công khai của một hình trong kho. Không lộ prompt_used, người tạo hay storage_key."""

    id: UUID
    title: str
    kind: ElementKind
    subject_pack: str
    tags: list[str]
    status: ElementStatus
    has_alpha: bool
    width: int
    height: int
    usage_count: int
    image_url: str

    @classmethod
    def from_element(cls, element: VisualElement, image_url: str) -> "ElementResponse":
        return cls(
            id=element.id,
            title=element.title,
            kind=element.kind,
            subject_pack=element.subject_pack,
            tags=list(element.tags),
            status=element.status,
            has_alpha=element.has_alpha,
            width=element.width,
            height=element.height,
            usage_count=element.usage_count,
            image_url=image_url,
        )


class ElementPage(BaseModel):
    """Một trang kết quả tìm kiếm kho hình."""

    items: list[ElementResponse]
    total: int


class UpdateElementRequest(BaseModel):
    """Admin duyệt trạng thái, đổi tên hiển thị hoặc thẻ tìm kiếm của hình."""

    status: ElementStatus | None = None
    title: str | None = None
    tags: list[str] | None = Field(default=None, max_length=MAX_TAGS)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Tên hình không được để trống.")
        if len(cleaned) > MAX_TITLE_LEN:
            raise ValueError(f"Tên hình tối đa {MAX_TITLE_LEN} ký tự.")
        return cleaned

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for tag in value:
            item = tag.strip()
            if not item:
                raise ValueError("Thẻ không được để trống.")
            if len(item) > MAX_TAG_LEN:
                raise ValueError(f"Mỗi thẻ tối đa {MAX_TAG_LEN} ký tự.")
            cleaned.append(item)
        return cleaned

    @model_validator(mode="after")
    def _reject_explicit_nulls(self) -> "UpdateElementRequest":
        for field_name in ("status", "title", "tags"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"Trường {field_name} không được để trống.")
        return self
