from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domains.materials.models import IndexingStatus


class PageRange(BaseModel):
    """Một khoảng trang (với PPTX là khoảng slide), tính cả hai đầu."""

    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)


class ReadPagesRequest(PageRange):
    """Khoảng trang giáo viên muốn đọc thêm."""


class IndexingProgress(PageRange):
    """Khoảng trang của lần đọc nền đang chạy hoặc vừa lỗi, và số trang đã OCR trong đó."""

    ocr_done: int
    ocr_total: int


class MaterialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    content_type: str
    file_size: int
    char_count: int
    page_count: int = 1
    # Rỗng khi file không có trang, PDF dài đang chờ chọn khoảng trang, hoặc tài liệu tải lên
    # trước khi có trường này (section_count > 0: đã đọc cả file).
    pages_read: list[PageRange] = Field(default_factory=list)
    ocr_used: bool = False
    indexing_status: IndexingStatus = IndexingStatus.READY
    indexing_error: str | None = None
    # Chỉ có khi indexing_status khác "ready".
    indexing_progress: IndexingProgress | None = None
    section_count: int = 0
    created_at: datetime


class PageThumbnail(BaseModel):
    """Ảnh thu nhỏ của một trang."""

    page: int
    # JPEG dạng data URL; None khi trang không vẽ được.
    image: str | None


class MaterialImageResponse(BaseModel):
    """Một hình lấy từ tài liệu."""

    id: UUID
    material_id: UUID
    section_code: str
    page_label: str
    image_url: str  # máy chủ tạo từ storage_key
    width: int
    height: int
