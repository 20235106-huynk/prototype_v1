from fastapi import APIRouter

from app.core.database import Base
from app.domains.auth.models import User, UserRole
from app.domains.auth.router import admin_router, auth_router
from app.domains.credits.models import CreditTransaction, CreditTransactionType
from app.domains.credits.router import credits_router
# TODO(PR-FLOW-01): Import và xuất thêm Lecture để Alembic và admin thấy bảng mới.
from app.domains.lectures.models import (
    CustomSubjectPack,
    LectureJob,
    LectureJobStatus,
    LectureOutputMode,
)
from app.domains.lectures.router import lectures_router, packs_router
from app.domains.materials.models import LearningMaterial, MaterialSection
from app.domains.materials.router import materials_router

# TODO(PR-FLOW-12): Import Curriculum, CurriculumItem khi có migration 0005.
# TODO(PR-LIB-02): Import và xuất VisualElement (bảng visual_elements).
api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(admin_router)
api_router.include_router(credits_router)
api_router.include_router(packs_router)
api_router.include_router(materials_router)
# TODO(PR-FLOW-12): Đăng ký curricula_router khi các endpoint đã làm xong.
api_router.include_router(lectures_router)

__all__ = [
    "Base",
    "CreditTransaction",
    "CreditTransactionType",
    "CustomSubjectPack",
    "LearningMaterial",
    "LectureJob",
    "LectureJobStatus",
    "LectureOutputMode",
    "MaterialSection",
    "User",
    "UserRole",
    "api_router",
]
