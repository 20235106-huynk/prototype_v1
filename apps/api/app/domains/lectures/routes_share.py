"""Link chia sẻ video: giáo viên bật tắt, học sinh xem không cần đăng nhập."""

import secrets

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import rate_limit
from app.core.storage import get_private_storage
from app.domains.lectures.access import get_owned_lecture
from app.domains.lectures.lecture_view import latest_video_run
from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, RunKind
from app.domains.lectures.runs import conflict
from app.domains.lectures.schemas import SharedVideo, ShareLink

router = APIRouter(tags=["Share"])

# Cả trường thường ra mạng bằng một IP. 300 lần mỗi phút đủ cho 6 lớp 45 học sinh mở cùng lúc.
# Không cần siết để chống dò link: token có 256 bit ngẫu nhiên. Mức này chỉ để đỡ tải cho DB.
limit_share_view = rate_limit("share", max_requests=300, window_seconds=60, by_ip=True)


@router.put("/lectures/{lecture_id}/share", response_model=ShareLink)
async def enable_share(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> ShareLink:
    """Bật link chia sẻ. Đang bật thì giữ link cũ; tắt rồi bật lại thì ra link mới."""
    if latest_video_run(lecture) is None:
        raise conflict("not_ready", "Bài giảng chưa có video để chia sẻ.")
    # Khóa và đọc lại: bấm đúp thì lần sau nhận đúng link của lần trước.
    await db.refresh(lecture, ["share_token"], with_for_update=True)
    token = lecture.share_token or secrets.token_urlsafe(32)
    lecture.share_token = token
    await db.commit()
    return ShareLink(share_token=token, url=f"/s/{token}")


@router.delete("/lectures/{lecture_id}/share", status_code=status.HTTP_204_NO_CONTENT)
async def disable_share(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Tắt link chia sẻ. Video của giáo viên không bị xóa."""
    # Khóa và đọc lại: link vừa bật ở tab khác cũng phải tắt.
    await db.refresh(lecture, ["share_token"], with_for_update=True)
    lecture.share_token = None
    await db.commit()


@router.get(
    "/share/{token}", response_model=SharedVideo, dependencies=[Depends(limit_share_view)]
)
async def get_shared_video(
    token: str, response: Response, db: AsyncSession = Depends(get_db)
) -> SharedVideo:
    """Công khai. Chỉ trả tên bài, chapters và URL video có hạn; link đã tắt trả 404."""
    # Chỉ đọc đúng các cột được phép công khai.
    video = (
        await db.execute(
            select(Lecture.title, LectureJob.video_key, LectureJob.video_chapters)
            .join(LectureJob, LectureJob.lecture_id == Lecture.id)
            .where(
                Lecture.share_token == token,
                LectureJob.kind == RunKind.VIDEO,
                LectureJob.status == LectureJobStatus.COMPLETED,
                LectureJob.video_key.is_not(None),
            )
            .order_by(LectureJob.created_at.desc())
            .limit(1)
        )
    ).first()
    if video is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Link không còn hoạt động."
        )
    response.headers["Cache-Control"] = "no-store"
    return SharedVideo(
        title=video.title,
        video_url=await get_private_storage().get_signed_url(video.video_key),
        chapters=video.video_chapters or [],
    )
