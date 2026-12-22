"""Tiêu chuẩn đầu vào, đầu ra theo gói môn học. Chỉ báo chỗ thiếu, không chặn. Chưa nối vào app."""

from pydantic import BaseModel, Field

from app.media.figures import FigureKind
from app.media.slide_spec import SlideDeckSpec

# TODO(PR-FLOW-13): Tiêu chuẩn mặc định của 7 gói sẽ nằm ở standards/defaults.json (chưa tạo),
# nội dung khớp bảng ở spec/05 mục 3.3.


class LessonActivity(BaseModel):
    """Một hoạt động trong tiết dạy, ví dụ mở đầu hoặc luyện tập."""

    activity: str
    time_share: float = Field(ge=0.0, le=1.0, description="Phần thời gian của tiết, từ 0 đến 1")


class SubjectStandards(BaseModel):
    lesson_structure: list[LessonActivity] = Field(default_factory=list)
    required_inputs: list[str] = Field(default_factory=list)
    required_outputs: list[str] = Field(default_factory=list)
    # Loại hình khoa học môn này được vẽ. Để trống thì không vẽ.
    # TODO(PR-PIPE-14): Khai báo cho các gói Toán, Lý, Hóa trong standards/defaults.json.
    figure_kinds: list[FigureKind] = Field(default_factory=list)


def choose_lesson_structure(
    curriculum_structure: list[LessonActivity] | None,
    pack_standards: SubjectStandards | None,
    general_standards: SubjectStandards,
) -> list[LessonActivity]:
    """Lấy khung tiết của chương trình nếu có, rồi tới gói môn, cuối cùng là gói general."""
    raise NotImplementedError("PR-FLOW-13")


def find_missing_inputs(standards: SubjectStandards, material_text: str) -> list[str]:
    """Sau khi đọc tài liệu: trả danh sách thứ tài liệu nên có mà đang thiếu."""
    raise NotImplementedError("PR-FLOW-13")


def find_missing_outputs(standards: SubjectStandards, deck: SlideDeckSpec) -> list[str]:
    """Sau khi soạn: trả danh sách thứ bộ slide phải có mà đang thiếu."""
    # TODO(PR-FLOW-13): Slide có câu hỏi do AI đặt thêm mang needs_review kèm lý do
    # "Câu hỏi do AI đặt, không có trong tài liệu".
    raise NotImplementedError("PR-FLOW-13")
