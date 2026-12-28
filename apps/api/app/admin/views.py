from typing import Any
from uuid import UUID

from fastapi import HTTPException, Request, status
from fastapi.responses import RedirectResponse, Response
from markupsafe import Markup
from sqladmin import Admin, ModelView, action
from sqladmin.authentication import AuthenticationBackend
from sqladmin.filters import AllUniqueStringValuesFilter, StaticValuesFilter
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.rate_limit import rate_limit
from app.core.security import hash_password, verify_password
from app.core.storage import get_private_storage
from app.domains import (
    CreditTransaction,
    Curriculum,
    CustomSubjectPack,
    ElementStatus,
    LearningMaterial,
    Lecture,
    LectureJob,
    MaterialSection,
    User,
    UserRole,
    VisualElement,
)
from app.domains.lectures.packs import publish_pack

limit_admin_login = rate_limit("admin-login", max_requests=10, window_seconds=60, by_ip=True)


class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        # SQLAdmin không chạy dependency của FastAPI nên gọi thẳng. Mở trang đăng nhập (GET) không
        # đi qua hàm này; lỗi 429 được SQLAdmin hiện thành trang báo lỗi.
        await limit_admin_login(request)
        form = await request.form()
        email = str(form.get("username", "")).lower().strip()
        password = str(form.get("password", ""))

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(User).where(User.email == email))
            user = result.scalar_one_or_none()
            if (
                user
                and user.is_active
                and user.role == UserRole.ADMIN
                and verify_password(password, user.hashed_password)
            ):
                request.session.update(
                    {
                        "admin_user_id": str(user.id),
                        "session_version": user.session_version,
                    }
                )
                return True
        return False

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        admin_user_id = request.session.get("admin_user_id")
        if not admin_user_id:
            return False
        try:
            uid = UUID(admin_user_id)
        except ValueError:
            return False
        async with AsyncSessionLocal() as db:
            user = await db.get(User, uid)
            return bool(
                user
                and user.is_active
                and user.role == UserRole.ADMIN
                and request.session.get("session_version", 0) == user.session_version
            )


class UserAdmin(ModelView, model=User):
    name = "User"
    name_plural = "Users"
    icon = "fa-solid fa-users"
    column_list = [
        User.email,
        User.full_name,
        User.role,
        User.is_active,
        User.credit_balance,
        User.created_at,
    ]
    column_searchable_list = [User.email, User.full_name]
    column_sortable_list = [User.created_at, User.credit_balance, User.email]
    form_excluded_columns = [
        User.materials,
        User.lectures,
        User.lecture_jobs,
        User.credit_transactions,
        # Đổi chủ gói ở đây sẽ biến gói công khai thành gói của giáo viên.
        User.custom_packs,
        # Đổi số dư phải qua CreditService.adjust_credits để có dòng trong sổ cái
        # (POST /api/v1/admin/users/{id}/credits).
        User.credit_balance,
        # Bộ đếm do hệ thống tự ghi.
        User.daily_extraction_count,
        User.extraction_quota_date,
        User.deleted_outline_runs,
        User.deleted_narration_runs,
        User.deleted_runs_date,
        User.session_version,
        User.created_at,
        User.updated_at,
    ]

    async def on_model_change(
        self,
        data: dict[str, Any],
        model: Any,
        is_created: bool,
        request: Request,
    ) -> None:
        raw_pw = data.get("hashed_password")
        if not is_created and raw_pw and raw_pw != model.hashed_password:
            # Form luôn gửi lại chuỗi băm cũ khi sửa tên/quyền; chỉ hủy phiên khi mật khẩu đổi.
            model.revoke_sessions()
        if raw_pw and not str(raw_pw).startswith("$argon2"):
            data["hashed_password"] = hash_password(str(raw_pw))
        if "email" in data and data["email"]:
            data["email"] = str(data["email"]).lower().strip()


class CreditTransactionAdmin(ModelView, model=CreditTransaction):
    name = "Credit Transaction"
    name_plural = "Credit Ledger"
    icon = "fa-solid fa-coins"
    can_create = False
    can_delete = False
    can_edit = False
    column_list = [
        CreditTransaction.user,
        CreditTransaction.tx_type,
        CreditTransaction.amount,
        CreditTransaction.balance_after,
        CreditTransaction.description,
        CreditTransaction.created_at,
    ]
    column_default_sort = [(CreditTransaction.created_at, True)]


class LearningMaterialAdmin(ModelView, model=LearningMaterial):
    name = "Learning Material"
    name_plural = "Learning Materials"
    icon = "fa-solid fa-file-lines"
    column_list = [
        LearningMaterial.filename,
        LearningMaterial.user,
        LearningMaterial.file_size,
        LearningMaterial.char_count,
        LearningMaterial.indexing_status,
        LearningMaterial.created_at,
    ]
    column_default_sort = [(LearningMaterial.created_at, True)]
    # Do hệ thống ghi trong lúc đọc nền; sửa tay sẽ làm hỏng lần đọc đang chạy.
    form_excluded_columns = [
        LearningMaterial.indexing_status,
        LearningMaterial.indexing_error,
        LearningMaterial.indexing_run_id,
        LearningMaterial.indexing_request,
        LearningMaterial.indexing_started_at,
        LearningMaterial.indexing_updated_at,
        LearningMaterial.ocr_draft,
    ]


class MaterialSectionAdmin(ModelView, model=MaterialSection):
    name = "Material Section"
    name_plural = "Document Index (Sections)"
    icon = "fa-solid fa-sitemap"
    column_list = [
        MaterialSection.material,
        MaterialSection.section_code,
        MaterialSection.heading,
        MaterialSection.page_label,
        MaterialSection.char_count,
    ]
    column_default_sort = [(MaterialSection.section_index, False)]


class LectureAdmin(ModelView, model=Lecture):
    name = "Lecture"
    name_plural = "Lectures"
    icon = "fa-solid fa-book"
    column_list = [
        Lecture.title,
        Lecture.user,
        Lecture.grade_level,
        Lecture.subject_pack,
        Lecture.status,
        Lecture.created_at,
    ]
    column_searchable_list = [Lecture.title]
    column_default_sort = [(Lecture.created_at, True)]
    form_excluded_columns = [Lecture.jobs, Lecture.created_at, Lecture.updated_at]


class LectureJobAdmin(ModelView, model=LectureJob):
    name = "Lecture Job"
    name_plural = "Lecture Jobs"
    icon = "fa-solid fa-chalkboard-user"
    column_list = [
        LectureJob.lecture,
        LectureJob.user,
        LectureJob.kind,
        LectureJob.status,
        LectureJob.progress,
        LectureJob.credit_cost,
        LectureJob.created_at,
    ]
    column_default_sort = [(LectureJob.created_at, True)]
    # Tiền hoàn lấy từ credit_cost, nên sửa nó là đổi được số credit hoàn lại.
    # run_input và deck_snapshot do hệ thống tự ghi, worker đọc lại khi chạy tiếp.
    form_excluded_columns = [
        LectureJob.credit_cost,
        LectureJob.run_input,
        LectureJob.deck_snapshot,
    ]


class CustomSubjectPackAdmin(ModelView, model=CustomSubjectPack):
    name = "Subject Pack"
    name_plural = "Custom Subject Packs"
    icon = "fa-solid fa-layer-group"
    column_list = [
        CustomSubjectPack.name,
        CustomSubjectPack.slug,
        CustomSubjectPack.user,
        CustomSubjectPack.pedagogical_framework,
        CustomSubjectPack.default_theme_name,
        CustomSubjectPack.is_public,
        CustomSubjectPack.created_at,
    ]
    column_default_sort = [(CustomSubjectPack.created_at, True)]
    # Tạo gói ở trang web. Bật công khai thì dùng nút bên dưới, để gói của giáo viên luôn được chép
    # ra bản sao; slug là khóa mà bài giảng và bản sao dựa vào.
    can_create = False
    form_excluded_columns = [
        CustomSubjectPack.user,
        CustomSubjectPack.slug,
        CustomSubjectPack.is_public,
        CustomSubjectPack.created_at,
        CustomSubjectPack.updated_at,
    ]

    @action(
        name="publish-copy",
        label="Công khai bản sao",
        confirmation_message="Tạo bản sao công khai của gói này? Gói gốc của giáo viên không đổi. "
        "Gói của Admin thì được công khai trực tiếp.",
        add_in_list=False,
        method="POST",
    )
    async def publish_copy(self, request: Request) -> Response:
        async with self.session_maker() as db:
            pack = await db.get(CustomSubjectPack, UUID(request.query_params["pks"]))
            if pack is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy gói môn học.")
            public = await publish_pack(db, pack)
            public_id = public.id
            await db.commit()
        url = request.url_for("admin:details", identity=self.identity, pk=public_id)
        return RedirectResponse(url, status_code=status.HTTP_303_SEE_OTHER)


class CurriculumAdmin(ModelView, model=Curriculum):
    name = "Curriculum"
    name_plural = "Curricula"
    icon = "fa-solid fa-list-check"
    column_list = [
        Curriculum.name,
        Curriculum.subject_name,
        Curriculum.grade_level,
        Curriculum.status,
        Curriculum.is_public,
        Curriculum.created_at,
    ]
    column_default_sort = [(Curriculum.created_at, True)]


async def _element_thumbnail(model: VisualElement, _attr: str) -> Markup:
    if not model.storage_key:
        return Markup("")
    url = await get_private_storage().get_signed_url(model.storage_key)
    return Markup(
        '<img src="{}" alt="{}" style="max-height:48px;max-width:72px;object-fit:contain;" />'
    ).format(url, model.title)


class VisualElementAdmin(ModelView, model=VisualElement):
    name = "Visual Element"
    name_plural = "Visual Elements"
    icon = "fa-solid fa-images"
    # Hình được sinh tự động từ luồng tạo slide; ẩn bằng status thay vì xóa để khỏi mất file.
    can_create = False
    can_delete = False
    column_list = [
        VisualElement.storage_key,
        VisualElement.title,
        VisualElement.subject_pack,
        VisualElement.kind,
        VisualElement.status,
        VisualElement.usage_count,
        VisualElement.created_at,
    ]
    column_labels = {VisualElement.storage_key: "Preview"}
    column_formatters = {VisualElement.storage_key: _element_thumbnail}
    column_formatters_detail = {VisualElement.storage_key: _element_thumbnail}
    column_searchable_list = [VisualElement.title, VisualElement.concept_key]
    column_sortable_list = [VisualElement.usage_count, VisualElement.created_at]
    column_default_sort = [(VisualElement.usage_count, True)]
    column_filters = [
        StaticValuesFilter(
            VisualElement.status,
            [(s.value, s.value) for s in ElementStatus],
            title="Status",
            parameter_name="status",
        ),
        AllUniqueStringValuesFilter(
            VisualElement.subject_pack,
            title="Subject Pack",
            parameter_name="subject_pack",
        ),
    ]
    form_columns = [
        VisualElement.title,
        VisualElement.tags,
        VisualElement.status,
        VisualElement.is_public,
    ]
    form_args = {
        "status": {
            "coerce": lambda v: v.value if isinstance(v, ElementStatus) else str(v),
        },
    }


def create_admin_auth() -> AdminAuth:
    return AdminAuth(
        secret_key=settings.ADMIN_SESSION_SECRET_KEY,
        # Máy local chạy http nên trình duyệt sẽ bỏ cookie chỉ dành cho https.
        https_only=not settings.is_local,
    )


def setup_admin(app: Any) -> Admin:
    admin = Admin(
        app=app,
        engine=engine,
        authentication_backend=create_admin_auth(),
        title=f"{settings.APP_NAME} Admin",
    )
    admin.add_view(UserAdmin)
    admin.add_view(CreditTransactionAdmin)
    admin.add_view(CustomSubjectPackAdmin)
    admin.add_view(LearningMaterialAdmin)
    admin.add_view(MaterialSectionAdmin)
    admin.add_view(LectureAdmin)
    admin.add_view(LectureJobAdmin)
    admin.add_view(CurriculumAdmin)
    admin.add_view(VisualElementAdmin)
    return admin
