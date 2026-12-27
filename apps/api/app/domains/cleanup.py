"""Dọn file của bài giảng, học liệu và chương trình dạy đã xóa.

Luôn xóa dòng trong DB và commit trước, xóa file sau. Làm ngược lại mà DB lỗi thì bài còn đó nhưng
mất hết hình và video. Làm theo thứ tự này mà kho file lỗi thì chỉ thừa vài file, có ghi log để dọn.
"""

import enum
import logging
from datetime import timedelta
from uuid import UUID

from sqlalchemy import Text, cast, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.redis import get_arq_pool
from app.core.storage import StorageProvider, get_private_storage, get_storage
from app.domains.curricula.models import Curriculum
from app.domains.lectures.models import Lecture, LectureJob
from app.domains.lectures.video_files import video_folder
from app.domains.materials.models import LearningMaterial

logger = logging.getLogger(__name__)

# Lần chạy vừa bị dừng, lượt nghe thử hay lượt đọc thêm trang có thể còn ghi file sau khi đã xóa.
# Phải dài hơn mọi việc đó; lần chạy lâu nhất là 30 phút (RUN_TIMEOUT_SEC).
SECOND_PASS_DELAY = timedelta(hours=1)


class FileOwner(str, enum.Enum):
    """Thứ sở hữu một thư mục file."""

    LECTURE = "lecture"
    MATERIAL = "material"
    CURRICULUM = "curriculum"


_MODELS = {
    FileOwner.LECTURE: Lecture,
    FileOwner.MATERIAL: LearningMaterial,
    FileOwner.CURRICULUM: Curriculum,
}


def _folders(owner: FileOwner, owner_id: UUID, user_id: UUID) -> list[tuple[StorageProvider, str]]:
    public, private = get_storage(), get_private_storage()
    if owner == FileOwner.LECTURE:
        folder = f"lectures/{owner_id}/"
        # Video cũ nằm ở lectures/<id>/videos/ trong kho riêng tư (spec/08, bước 4).
        return [(public, folder), (private, folder), (private, video_folder(owner_id))]
    if owner == FileOwner.MATERIAL:
        folder = f"materials/{user_id}/{owner_id}/"
        return [(public, folder), (private, folder)]
    return [(private, f"curricula/{user_id}/{owner_id}/")]


async def _is_used(
    db: AsyncSession, storage: StorageProvider, folder: str, user_id: UUID
) -> bool:
    """Còn bài giảng hay chương trình nào của người này trỏ tới file trong thư mục không.

    Bài nhân bản và hình lấy từ tài liệu đều được chép sang thư mục riêng, nên bình thường là không.
    Vẫn kiểm tra vì xóa nhầm thì không lấy lại được.
    """
    if storage.private:
        used = or_(
            exists().where(LectureJob.user_id == user_id, LectureJob.video_key.startswith(folder)),
            exists().where(
                Curriculum.user_id == user_id, Curriculum.storage_key.startswith(folder)
            ),
        )
    else:
        # Khóa hình và lời đọc nằm trong JSON của slide, kể cả previous_slide.
        used = or_(
            exists().where(
                Lecture.user_id == user_id,
                or_(
                    cast(Lecture.deck_json, Text).contains(folder),
                    cast(Lecture.deck_previous_json, Text).contains(folder),
                ),
            ),
            exists().where(
                LectureJob.user_id == user_id,
                or_(
                    cast(LectureJob.deck_snapshot, Text).contains(folder),
                    cast(LectureJob.run_input, Text).contains(folder),
                ),
            ),
        )
    return bool(await db.scalar(select(used)))


async def remove_files(owner: FileOwner, owner_id: UUID, user_id: UUID) -> None:
    """Xóa các thư mục file của một thứ không còn trong DB. Không ném lỗi, chỉ ghi log.

    Dòng DB vẫn còn, hoặc file còn nơi khác dùng, thì giữ lại.
    """
    for storage, folder in _folders(owner, owner_id, user_id):
        place = "private" if storage.private else "public"
        try:
            async with AsyncSessionLocal() as db:
                keep = await db.get(_MODELS[owner], owner_id) is not None or await _is_used(
                    db, storage, folder, user_id
                )
            if keep:
                logger.warning("Kept files under %s (%s storage): still in use", folder, place)
                continue
            await storage.delete_prefix(folder)
        except Exception:
            logger.exception("Could not delete files under %s (%s storage)", folder, place)


async def remove_files_twice(owner: FileOwner, owner_id: UUID, user_id: UUID) -> None:
    """Xóa ngay, và hẹn worker xóa lần nữa sau SECOND_PASS_DELAY để dọn file ghi muộn.

    Lần sau cũng là lần thử lại nếu bây giờ kho file đang lỗi. Gọi bằng BackgroundTasks, sau khi
    đã commit, để người dùng không phải chờ kho file.
    """
    try:
        pool = await get_arq_pool()
        await pool.enqueue_job(
            "remove_deleted_files",
            owner.value,
            str(owner_id),
            str(user_id),
            _job_id=f"cleanup:{owner.value}:{owner_id}",
            _defer_by=SECOND_PASS_DELAY,
        )
    except Exception:
        logger.exception("Could not schedule the second cleanup of %s %s", owner.value, owner_id)
    await remove_files(owner, owner_id, user_id)
