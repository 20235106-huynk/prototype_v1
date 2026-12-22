from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PageRange(BaseModel):
    """Một khoảng trang (với PPTX là khoảng slide), tính cả hai đầu."""

    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)


class ReadPagesRequest(PageRange):
    """Khoảng trang giáo viên muốn đọc thêm."""

    # TODO(PR-FLOW-10): Khoảng ngược, ngoài file hoặc quá OCR_MAX_PAGES trang thì trả 422.


class MaterialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    content_type: str
    file_size: int
    char_count: int
    page_count: int = 1
    # TODO(PR-FLOW-10): PDF quá dài lúc tải lên chỉ trả page_count, pages_read để rỗng.
    pages_read: list[PageRange] = Field(default_factory=list)
    ocr_used: bool = False
    # TODO(PR-PIPE-02): Thêm indexing_status và indexing_error để web biết khi nào đọc xong.
    section_count: int = 0
    created_at: datetime


class MaterialImageResponse(BaseModel):
    """Một hình lấy từ tài liệu."""

    id: UUID
    material_id: UUID
    section_code: str
    page_label: str
    image_url: str  # máy chủ tạo từ storage_key
    width: int
    height: int
