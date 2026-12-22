from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MaterialResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    content_type: str
    file_size: int
    char_count: int
    # TODO(PR-FLOW-10): PDF quá dài lúc tải lên chỉ trả page_count, chưa đọc chữ.
    # Trả thêm pages_read và thêm kiểu cho yêu cầu chọn khoảng trang.
    page_count: int = 1
    ocr_used: bool = False
    # TODO(PR-PIPE-02): Thêm indexing_status và indexing_error để web biết khi nào đọc xong.
    section_count: int = 0
    created_at: datetime


# TODO(PR-PIPE-10): Thêm kiểu dữ liệu cho hình lấy từ tài liệu (bảng material_images).
