"""Chỗ lưu video trong kho riêng tư."""

import hashlib
from uuid import UUID


def video_folder(lecture_id: UUID) -> str:
    """Thư mục chứa mọi video của một bài.

    Học sinh thấy khóa file trong URL có hạn, nên băm ID để không lộ ID nội bộ.
    """
    return f"videos/{_digest(lecture_id)}/"


def video_file_key(lecture_id: UUID, job_id: UUID) -> str:
    # Mỗi lần chạy một file, để video cũ còn nguyên cho tới khi video mới xong.
    return f"{video_folder(lecture_id)}{_digest(job_id)}.mp4"


def _digest(value: UUID) -> str:
    return hashlib.sha256(value.bytes).hexdigest()[:32]
