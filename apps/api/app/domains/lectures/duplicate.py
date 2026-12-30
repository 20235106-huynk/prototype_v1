"""Nhân bản bài giảng: thông tin, dàn ý, slide và file hình. Không tốn credit."""

from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.cleanup import FileOwner, remove_files
from app.domains.lectures.models import Lecture
from app.domains.lectures.runs import conflict
from app.domains.lectures.slide_images import copy_deck_images, deck_of
from app.domains.lectures.source import narration_source_hash, outline_source_hash
from app.media.slide_spec import SlideDeckSpec

TITLE_SUFFIX = " (bản sao)"
MAX_TITLE = 200
# Không có trong danh sách (link chia sẻ, bộ slide trước, lần chạy) thì bài sao để trống.
COPIED_FIELDS = (
    "user_id",
    "material_id",
    "source_page_start",
    "source_page_end",
    "curriculum_item_id",
    "grade_level",
    "duration_minutes",
    "teaching_goals",
    "objectives",
    "subject_pack",
    "pack_version",
    "lesson_type_id",
    "activity_minutes",
    "ability_level",
    "pack_options",
    "language",
    "include_images",
    "status",
    "outline_json",
    "deck_json",
    "slides_source_hash",
    "render_options",
)


async def create_copy(db: AsyncSession, source: Lecture) -> Lecture:
    """Tạo và lưu bản sao. Chép xong file rồi mới ghi DB, để kho file lỗi không để lại bài dở."""
    copy = Lecture(
        **{name: getattr(source, name) for name in COPIED_FIELDS},
        id=uuid4(),
        source_lecture_id=source.id,
        # Giữ đuôi "(bản sao)" để phân biệt được cả khi tên gốc đã dài tối đa.
        title=source.title[: MAX_TITLE - len(TITLE_SUFFIX)] + TITLE_SUFFIX,
        content_version=1,
        jobs=[],
    )
    # Hash dàn ý gồm cả tên bài: tính lại, trừ khi dàn ý vốn đã cũ.
    fresh = source.outline_source_hash == outline_source_hash(source)
    copy.outline_source_hash = outline_source_hash(copy) if fresh else None
    deck = deck_of(source)
    copy_id, user_id = copy.id, copy.user_id
    # Đóng giao dịch đọc để không giữ kết nối trong lúc chờ kho file.
    await db.commit()
    try:
        if deck:
            await _copy_slides(deck, copy_id)
            copy.deck_json = deck.model_dump(mode="json")
        db.add(copy)
        await db.commit()
    except Exception as error:
        await db.rollback()
        await remove_files(FileOwner.LECTURE, copy_id, user_id)
        if isinstance(error, IntegrityError):
            # Khóa ngoại không còn: bài gốc hoặc tài liệu vừa bị xóa trong lúc chép hình.
            raise conflict(
                "version_conflict", "Bài gốc vừa bị sửa hoặc xóa. Hãy tải lại rồi thử lại."
            ) from error
        raise
    return copy


async def _copy_slides(deck: SlideDeckSpec, lecture_id: UUID) -> None:
    # Khóa hình nằm trong hash lời đọc nên phải xét cũ/mới trước khi đổi khóa.
    fresh = [slide.narration_source_hash == narration_source_hash(slide) for slide in deck.slides]
    await copy_deck_images(deck, lecture_id)
    for slide, narration_fresh in zip(deck.slides, fresh, strict=True):
        slide.previous_slide = None
        slide.audio_key = slide.audio_hash = slide.audio_url = None
        slide.voice_takes = {}
        slide.narration_source_hash = narration_source_hash(slide) if narration_fresh else None
