"""Dữ liệu vào và ra của API /curricula."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.domains.lectures.standards_check import LessonActivity

CurriculumStatus = Literal["extracting", "draft", "ready", "failed"]


class CurriculumItem(BaseModel):
    """Một bài trong chương trình. Ô không có trong file thì để trống."""

    item_index: int = Field(ge=0)
    topic: str = ""
    lesson_title: str = ""
    periods: int | None = Field(default=None, ge=1, description="Số tiết")
    objectives: list[str] = Field(default_factory=list, description="Yêu cầu cần đạt")
    page_label: str | None = None


class CurriculumItemResponse(CurriculumItem):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    curriculum_id: UUID


class CreateCurriculumForm(BaseModel):
    """Gửi file (kèm khoảng trang) hoặc chữ dán vào. Không gửi gì thì tạo bảng rỗng để nhập tay."""

    name: str
    subject_name: str = ""
    grade_level: str = ""
    file: UploadFile | None = None
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    pasted_text: str | None = None


class UpdateCurriculumRequest(BaseModel):
    """Bảng giáo viên đã sửa. Đặt status = ready khi duyệt."""

    name: str
    subject_name: str = ""
    grade_level: str = ""
    lesson_structure: list[LessonActivity] | None = None
    items: list[CurriculumItem] = Field(default_factory=list)
    status: Literal["draft", "ready"] = "draft"
    is_public: bool = False  # chỉ Admin được đổi


class CurriculumResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    name: str
    subject_name: str
    grade_level: str
    status: CurriculumStatus
    lesson_structure: list[LessonActivity] | None = None
    error_message: str | None = None
    is_public: bool
    created_at: datetime
    updated_at: datetime


class CurriculumDetailResponse(CurriculumResponse):
    items: list[CurriculumItemResponse] = Field(default_factory=list)
