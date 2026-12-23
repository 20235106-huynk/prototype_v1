"""Link chia sẻ video: giáo viên bật tắt, học sinh xem không cần đăng nhập."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.not_implemented import not_implemented
from app.domains.lectures.access import get_owned_lecture
from app.domains.lectures.models import Lecture
from app.domains.lectures.schemas import SharedVideo, ShareLink

router = APIRouter(tags=["Share"])


@router.put("/lectures/{lecture_id}/share", response_model=ShareLink)
async def enable_share(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> ShareLink:
    """Bật link chia sẻ."""
    # TODO(PR-FLOW-08): Tạo share_token ngẫu nhiên khó đoán; bật lại thì tạo token mới.
    not_implemented("PR-FLOW-08", "tạo link chia sẻ")


@router.delete("/lectures/{lecture_id}/share", status_code=status.HTTP_204_NO_CONTENT)
async def disable_share(
    lecture: Lecture = Depends(get_owned_lecture),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Tắt link chia sẻ. Video của giáo viên không bị xóa."""
    # TODO(PR-FLOW-08): Xóa share_token.
    not_implemented("PR-FLOW-08", "tắt link chia sẻ")


@router.get("/share/{token}", response_model=SharedVideo)
async def get_shared_video(token: str, db: AsyncSession = Depends(get_db)) -> SharedVideo:
    """Công khai. Chỉ trả tên bài, chapters và URL video có hạn; link đã tắt trả 404."""
    # TODO(PR-FLOW-08): Trả video thành công mới nhất kèm video_chapters. Không trả chữ slide, ghi
    # chú, thông tin giáo viên.
    # TODO(PR-FLOW-08): Giới hạn tần suất theo IP bằng rate_limit(..., by_ip=True).
    not_implemented("PR-FLOW-08", "xem video được chia sẻ")
