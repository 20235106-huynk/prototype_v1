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
    page_count: int = 1
    ocr_used: bool = False
    section_count: int = 0
    created_at: datetime
