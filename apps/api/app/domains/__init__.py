from fastapi import APIRouter

from app.core.database import Base
from app.domains.auth.models import User, UserRole
from app.domains.auth.router import admin_router, auth_router
from app.domains.credits.models import CreditTransaction, CreditTransactionType
from app.domains.credits.router import credits_router
from app.domains.curricula.models import Curriculum, CurriculumItem, CurriculumStatus
from app.domains.curricula.router import curricula_router
from app.domains.elements.models import ElementKind, ElementStatus, VisualElement
from app.domains.elements.router import admin_elements_router, elements_router
from app.domains.lectures import (
    routes_lecture,
    routes_outline,
    routes_share,
    routes_slides,
    routes_video,
)
from app.domains.lectures.models import (
    CustomSubjectPack,
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.routes_packs import packs_router
from app.domains.materials.models import LearningMaterial, MaterialImage, MaterialSection
from app.domains.materials.router import materials_router
from app.domains.pronunciations.models import Pronunciation
from app.domains.pronunciations.router import pronunciations_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(admin_router)
api_router.include_router(credits_router)
api_router.include_router(packs_router)
api_router.include_router(materials_router)
api_router.include_router(elements_router)
api_router.include_router(admin_elements_router)
api_router.include_router(curricula_router)
api_router.include_router(pronunciations_router)
for routes in (routes_lecture, routes_outline, routes_slides, routes_video, routes_share):
    api_router.include_router(routes.router)

__all__ = [
    "Base",
    "CreditTransaction",
    "CreditTransactionType",
    "Curriculum",
    "CurriculumItem",
    "CurriculumStatus",
    "CustomSubjectPack",
    "ElementKind",
    "ElementStatus",
    "LearningMaterial",
    "Lecture",
    "LectureJob",
    "LectureJobStatus",
    "LectureStatus",
    "MaterialImage",
    "MaterialSection",
    "Pronunciation",
    "RunKind",
    "User",
    "UserRole",
    "VisualElement",
    "api_router",
]
