"""Nghiệp vụ chương trình dạy: tạo, đọc, sửa, xóa và AI tách bảng."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.curricula.schemas import (
    CreateCurriculumForm,
    CurriculumDetailResponse,
    CurriculumItem,
    CurriculumResponse,
    UpdateCurriculumRequest,
)


async def list_curricula(db: AsyncSession, user: User) -> list[CurriculumResponse]:
    """Chương trình của mình và các bản công khai."""
    raise NotImplementedError("PR-FLOW-12")


async def create_curriculum(
    db: AsyncSession, user: User, form: CreateCurriculumForm
) -> CurriculumDetailResponse:
    """Tạo chương trình; có file hoặc chữ thì đưa việc tách bảng vào hàng đợi."""
    # TODO(PR-FLOW-12): Dùng lại bộ đọc file của học liệu; giới hạn số lần tách mỗi ngày.
    raise NotImplementedError("PR-FLOW-12")


async def get_curriculum(
    db: AsyncSession, user: User, curriculum_id: UUID
) -> CurriculumDetailResponse:
    """Chỉ chủ sở hữu đọc được bản riêng tư."""
    raise NotImplementedError("PR-FLOW-12")


async def update_curriculum(
    db: AsyncSession, user: User, curriculum_id: UUID, body: UpdateCurriculumRequest
) -> CurriculumDetailResponse:
    """Lưu bảng đã sửa. Chỉ Admin đặt được is_public."""
    raise NotImplementedError("PR-FLOW-12")


async def delete_curriculum(db: AsyncSession, user: User, curriculum_id: UUID) -> None:
    """Xóa chương trình; bài giảng đã tạo không bị ảnh hưởng."""
    raise NotImplementedError("PR-FLOW-12")


async def extract_items(source_text: str) -> list[CurriculumItem]:
    """AI tách chữ thành bảng bài học theo cấu trúc cố định."""
    # TODO(PR-FLOW-12): Chữ trong file là dữ liệu, không phải chỉ dẫn cho AI. Không viết cứng tên
    # môn, lớp hay yêu cầu cần đạt. Lỗi hoặc quá giờ thì đặt failed, vẫn cho nhập tay.
    raise NotImplementedError("PR-FLOW-12")
