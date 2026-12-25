"""Nghiệp vụ chương trình dạy: tạo, đọc, sửa, xóa, tính phí và hoàn tiền."""

import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.redis import get_arq_pool
from app.core.storage import get_private_storage
from app.domains.auth.models import User, UserRole
from app.domains.cleanup import FileOwner, remove_files
from app.domains.credits.daily_quota import add_use
from app.domains.credits.models import CreditTransaction, CreditTransactionType
from app.domains.credits.service import CreditService
from app.domains.curricula import extraction
from app.domains.curricula.models import Curriculum, CurriculumItem, CurriculumStatus
from app.domains.curricula.schemas import (
    CreateCurriculumForm,
    CurriculumDetailResponse,
    CurriculumResponse,
    ExtractionQuota,
    UpdateCurriculumRequest,
)
from app.domains.lectures.pricing import cost_within_quota, free_extractions_left
from app.domains.lectures.schemas import ConflictDetail
from app.domains.materials.router import MAX_UPLOAD_BYTES

logger = logging.getLogger(__name__)


def queue_job_id(curriculum_id: UUID) -> str:
    """Mã của việc tách bảng trong hàng đợi ARQ, để tra được nó trên Redis."""
    return f"curriculum:{curriculum_id}"


def _error(code: int, message: str) -> HTTPException:
    return HTTPException(status_code=code, detail=message)


def _conflict(code: str, message: str) -> HTTPException:
    detail = ConflictDetail(code=code, message=message).model_dump()
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _not_found() -> HTTPException:
    # Của người khác cũng trả 404 để không lộ là chương trình có tồn tại.
    return _error(status.HTTP_404_NOT_FOUND, "Không tìm thấy chương trình.")


async def _load(db: AsyncSession, curriculum_id: UUID, *, lock: bool = False) -> Curriculum | None:
    query = (
        select(Curriculum)
        .where(Curriculum.id == curriculum_id)
        .options(selectinload(Curriculum.items))
        .execution_options(populate_existing=True)
    )
    if lock:
        query = query.with_for_update()
    return await db.scalar(query)


async def _lock_editable(db: AsyncSession, user: User, curriculum_id: UUID) -> Curriculum:
    curriculum = await _load(db, curriculum_id, lock=True)
    if curriculum is None or (curriculum.user_id != user.id and user.role != UserRole.ADMIN):
        raise _not_found()
    return curriculum


async def list_curricula(db: AsyncSession, user: User) -> list[CurriculumResponse]:
    """Chương trình của mình và các bản công khai."""
    public = Curriculum.is_public & (Curriculum.status == CurriculumStatus.READY)
    rows = await db.scalars(
        select(Curriculum)
        .where(or_(Curriculum.user_id == user.id, public))
        .order_by(Curriculum.created_at.desc())
    )
    return [CurriculumResponse.model_validate(row) for row in rows]


async def get_curriculum(
    db: AsyncSession, user: User, curriculum_id: UUID
) -> CurriculumDetailResponse:
    """Chỉ chủ sở hữu đọc được bản riêng tư."""
    curriculum = await _load(db, curriculum_id)
    if curriculum is None or (
        curriculum.user_id != user.id
        and not (curriculum.is_public and curriculum.status == CurriculumStatus.READY)
    ):
        raise _not_found()
    return CurriculumDetailResponse.model_validate(curriculum)


async def extraction_quota(db: AsyncSession, user: User) -> ExtractionQuota:
    free_left = await free_extractions_left(db, user_id=user.id)
    return ExtractionQuota(free_left=free_left, cost=cost_within_quota(free_left))


# --- Tạo ---


async def _read_source_form(form: CreateCurriculumForm) -> tuple[str, bytes, tuple[int, int] | None]:
    """Kiểm tra nguồn và báo lỗi sớm. Trả (đuôi file, nội dung, khoảng trang của PDF)."""
    if form.file and form.pasted_text:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Chỉ gửi file hoặc chữ dán vào, không gửi cả hai."
        )
    if form.file:
        extension = Path(form.file.filename or "").suffix.lower()
        if extension not in extraction.SOURCE_EXTENSIONS:
            raise _error(
                status.HTTP_400_BAD_REQUEST,
                "Chỉ nhận file .xlsx, .docx, .pdf, .txt hoặc .md.",
            )
        content = await form.file.read(MAX_UPLOAD_BYTES + 1)
    else:
        extension, content = ".txt", (form.pasted_text or "").encode()
    if len(content) > MAX_UPLOAD_BYTES:
        raise _error(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Dung lượng tải lên vượt quá 25 MB.")

    if extension == ".pdf":
        # PDF scan phải OCR, nên để worker đọc chữ.
        return extension, content, await extraction.check_pdf(
            content, form.page_start, form.page_end
        )
    try:
        text = await extraction.read_source(f"source{extension}", content)
    except HTTPException:
        raise
    except Exception as error:
        raise _error(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "File bị hỏng, không đọc được."
        ) from error
    if not text:
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "Không tìm thấy chữ trong nội dung.")
    return extension, content, None


async def create_curriculum(
    db: AsyncSession, user: User, form: CreateCurriculumForm
) -> CurriculumDetailResponse:
    """Tạo chương trình; có file hoặc chữ thì đưa việc tách bảng vào hàng đợi."""
    curriculum = Curriculum(
        id=uuid.uuid4(),
        user_id=user.id,
        name=form.name,
        subject_name=form.subject_name,
        grade_level=form.grade_level,
        status=CurriculumStatus.DRAFT,
        items=[],
    )
    if not form.file and not form.pasted_text:
        db.add(curriculum)
        await db.commit()
        return CurriculumDetailResponse.model_validate(curriculum)

    # Trả kết nối DB về pool trước khi đọc file và tải lên kho.
    await db.commit()
    extension, content, page_range = await _read_source_form(form)
    curriculum.status = CurriculumStatus.EXTRACTING
    curriculum.storage_key = f"curricula/{user.id}/{curriculum.id}/source{extension}"
    curriculum_id, user_id = curriculum.id, user.id
    await get_private_storage().upload_bytes(curriculum.storage_key, content)

    try:
        await _add_and_charge(db, curriculum, form.expected_cost)
        await db.commit()
    except Exception:
        await db.rollback()
        await remove_files(FileOwner.CURRICULUM, curriculum_id, user_id)
        raise

    try:
        pool = await get_arq_pool()
        await pool.enqueue_job(
            "extract_curriculum",
            str(curriculum.id),
            *(page_range or (None, None)),
            _job_id=queue_job_id(curriculum.id),
        )
    except Exception as error:
        logger.exception("Could not enqueue curriculum %s", curriculum.id)
        await fail_extraction(
            db, curriculum_id=curriculum.id, reason="Không đưa được vào hàng đợi."
        )
        raise _error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Hệ thống đang bận, chưa tách được bảng. Bạn không bị trừ credit.",
        ) from error
    return CurriculumDetailResponse.model_validate(curriculum)


async def _add_and_charge(
    db: AsyncSession, curriculum: Curriculum, expected_cost: int | None
) -> None:
    # Khóa dòng user trước khi đếm, để hai yêu cầu cùng lúc không cùng dùng lượt miễn phí cuối.
    user = await db.scalar(
        select(User)
        .where(User.id == curriculum.user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    cost = cost_within_quota(await free_extractions_left(db, user_id=user.id))
    if expected_cost is not None and expected_cost != cost:
        raise _conflict(
            "cost_changed", f"Phí vừa đổi thành {cost} credit. Bạn xem lại rồi bấm lần nữa nhé."
        )
    # Tính lượt ngay khi tạo, để gửi nhiều file cùng lúc không vượt được hạn mức.
    user.daily_extraction_count, user.extraction_quota_date = add_use(
        user.daily_extraction_count, user.extraction_quota_date
    )
    db.add(curriculum)
    await db.flush()
    if cost > 0:
        await CreditService.adjust_credits(
            db,
            user_id=curriculum.user_id,
            amount=-cost,
            tx_type=CreditTransactionType.JOB_CHARGE,
            description="Tách bảng chương trình dạy",
            idempotency_key=f"curriculum_charge:{curriculum.id}",
        )


# --- Hoàn tiền ---


async def _refund_extraction(db: AsyncSession, curriculum: Curriculum, reason: str) -> None:
    """Trả lại lượt trong ngày và hoàn đúng số credit đã thu. Không commit.

    Chỉ gọi một lần cho mỗi bảng, khi đang khóa dòng curriculum còn ở extracting.
    """
    await db.execute(
        update(User)
        .where(
            User.id == curriculum.user_id,
            # Sang ngày mới thì bộ đếm đã là của ngày khác.
            User.extraction_quota_date == curriculum.created_at.astimezone(UTC).date(),
            User.daily_extraction_count > 0,
        )
        .values(daily_extraction_count=User.daily_extraction_count - 1)
        .execution_options(synchronize_session=False)
    )
    charge = await db.scalar(
        select(CreditTransaction).where(
            CreditTransaction.idempotency_key == f"curriculum_charge:{curriculum.id}"
        )
    )
    if charge is not None:
        await CreditService.adjust_credits(
            db,
            user_id=charge.user_id,
            amount=-charge.amount,
            tx_type=CreditTransactionType.JOB_REFUND,
            description=f"Refund: {reason}",
            idempotency_key=f"curriculum_refund:{curriculum.id}",
        )


async def fail_extraction(
    db: AsyncSession, *, curriculum_id: UUID, reason: str, stale_before: datetime | None = None
) -> bool:
    """Đặt failed và hoàn phí nếu bảng vẫn đang tách. Hàm này commit `db`.

    Có `stale_before` thì chỉ thu hồi khi updated_at vẫn cũ hơn mốc đó.
    """
    curriculum = await _load(db, curriculum_id, lock=True)
    if (
        curriculum is None
        or curriculum.status != CurriculumStatus.EXTRACTING
        or (stale_before is not None and curriculum.updated_at >= stale_before)
    ):
        await db.rollback()
        return False
    curriculum.status = CurriculumStatus.FAILED
    curriculum.error_message = reason
    await _refund_extraction(db, curriculum, reason)
    await db.commit()
    return True


# --- Sửa, xóa ---


async def update_curriculum(
    db: AsyncSession, user: User, curriculum_id: UUID, body: UpdateCurriculumRequest
) -> CurriculumDetailResponse:
    """Lưu bảng đã sửa. Chỉ Admin đặt được is_public."""
    curriculum = await _lock_editable(db, user, curriculum_id)
    if curriculum.status == CurriculumStatus.EXTRACTING:
        raise _conflict("run_active", "AI đang tách bảng, hãy đợi xong rồi sửa.")
    if body.status == "ready" and not any(item.lesson_title.strip() for item in body.items):
        raise _error(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Cần ít nhất một bài có tên trước khi duyệt."
        )

    # Sửa tại chỗ theo id để bài giảng đã tạo không mất liên kết.
    unused = {item.id: item for item in curriculum.items}
    items: list[CurriculumItem] = []
    for index, data in enumerate(body.items):
        if data.id is None:
            item = CurriculumItem()
        elif (item := unused.pop(data.id, None)) is None:
            raise _error(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Có bài không thuộc chương trình này hoặc bị gửi hai lần. Hãy tải lại trang.",
            )
        for field, value in data.model_dump(exclude={"id", "item_index"}).items():
            setattr(item, field, value)
        item.item_index = index
        items.append(item)
    curriculum.items = items

    curriculum.name = body.name
    curriculum.subject_name = body.subject_name
    curriculum.grade_level = body.grade_level
    curriculum.lesson_structure = (
        None
        if body.lesson_structure is None
        else [activity.model_dump() for activity in body.lesson_structure]
    )
    curriculum.status = CurriculumStatus(body.status)
    if user.role == UserRole.ADMIN and "is_public" in body.model_fields_set:
        curriculum.is_public = body.is_public
    # Đặt rõ, vì chỉ sửa bài thì dòng chương trình không đổi.
    curriculum.updated_at = datetime.now(UTC)
    await db.commit()
    return CurriculumDetailResponse.model_validate(curriculum)


async def delete_curriculum(db: AsyncSession, user: User, curriculum_id: UUID) -> UUID:
    """Xóa chương trình; bài giảng đã tạo không bị ảnh hưởng. Trả ID chủ sở hữu để dọn file gốc.

    Bảng còn trong hàng đợi thì hoàn credit và trả lại lượt miễn phí. Worker đã bắt đầu tách thì
    không hoàn credit (như cancel_run) và cũng mất lượt; còn dừng dàn ý hay lời đọc bằng cancel_run
    thì lúc nào cũng được trả lại lượt.
    """
    curriculum = await _lock_editable(db, user, curriculum_id)
    if (
        curriculum.status == CurriculumStatus.EXTRACTING
        and curriculum.extraction_started_at is None
    ):
        await _refund_extraction(db, curriculum, "Xóa chương trình khi còn chờ tách bảng.")
    owner_id = curriculum.user_id
    await db.delete(curriculum)
    await db.commit()
    return owner_id
