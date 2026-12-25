"""Test quyền riêng tư và bản nháp AI của gói môn học."""

import uuid

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures.models import CustomSubjectPack
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS, resolve_subject_pack
from app.domains.lectures.schemas import SubjectPackDraft
from tests.conftest import auth_headers

PACKS = "/api/v1/packs"
DESIGN = {
    "preferred_elements": ["vocab_card", "mini_quiz"],
    "visual_style_prompt": "flat vector, no text",
    "background_motif": "clean_cards",
}


def _pack_body(**fields: object) -> dict:
    return {
        "name": "Dược lý",
        "pedagogical_framework": "Ca lâm sàng",
        "competency_standards": ["Nắm cơ chế tác dụng"],
        "slide_blueprint_rules": "Mở đầu, cơ chế, ca bệnh, tóm tắt.",
        "teacher_style_guidelines": "Giảng ngắn gọn, có ví dụ.",
        "preferred_layouts": ["title", "bullets", "summary"],
        "critic_rubric": ["Bám sát tài liệu gốc"],
    } | fields


async def _create_pack(client: httpx.AsyncClient, user: User, **fields: object) -> dict:
    response = await client.post(PACKS, json=_pack_body(**fields), headers=auth_headers(user))
    assert response.status_code == 201
    return response.json()


async def _listed_pack(
    client: httpx.AsyncClient, slug: str, user: User | None = None
) -> dict | None:
    """Gói `slug` trong danh sách mà user thấy; user=None là khách chưa đăng nhập."""
    headers = auth_headers(user) if user else {}
    response = await client.get(PACKS, headers=headers)
    assert response.status_code == 200
    return next((p for p in response.json() if p["id"] == slug), None)


@pytest.fixture
async def other_user(db_session: AsyncSession) -> User:
    user = User(email=f"{uuid.uuid4()}@example.com", hashed_password="x", credit_balance=0)
    db_session.add(user)
    await db_session.commit()
    return user


async def test_generate_draft_is_valid_and_free(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
) -> None:
    assert settings.COST_PACK_ASSISTANT == 0
    balance = normal_user.credit_balance

    response = await client.post(
        f"{PACKS}/generate-draft", json={"subject_name": "Dược lý"}, headers=user_headers
    )

    assert response.status_code == 200
    draft = SubjectPackDraft.model_validate(response.json())
    assert draft.name == "Dược lý"
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == balance
    charges = await db_session.scalar(
        select(func.count())
        .select_from(CreditTransaction)
        .where(CreditTransaction.user_id == normal_user.id)
    )
    assert charges == 0


async def test_private_pack_is_listed_only_for_owner(
    client: httpx.AsyncClient, normal_user: User, other_user: User, admin_user: User
) -> None:
    slug = (await _create_pack(client, normal_user))["id"]

    mine = await _listed_pack(client, slug, normal_user)
    assert mine["is_owned"] and not mine["is_public"]
    for viewer in (other_user, admin_user, None):
        assert await _listed_pack(client, slug, viewer) is None


async def test_private_pack_slug_falls_back_to_general(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    other_user: User,
) -> None:
    slug = (await _create_pack(client, normal_user))["id"]

    assert (await resolve_subject_pack(db_session, slug, normal_user.id)).id == slug
    for user_id in (other_user.id, None):
        assert (await resolve_subject_pack(db_session, slug, user_id)).id == "general"


async def test_owner_can_update_and_delete(client: httpx.AsyncClient, normal_user: User) -> None:
    slug = (await _create_pack(client, normal_user))["id"]
    url, headers = f"{PACKS}/{slug}", auth_headers(normal_user)

    updated = await client.put(url, json=_pack_body(name="Tên mới"), headers=headers)
    assert updated.status_code == 200
    assert (await _listed_pack(client, slug, normal_user))["name"] == "Tên mới"

    assert (await client.delete(url, headers=headers)).status_code == 204
    assert await _listed_pack(client, slug, normal_user) is None


async def test_design_fields_are_saved_copied_and_kept(
    client: httpx.AsyncClient, normal_user: User
) -> None:
    def design(pack: dict) -> dict:
        return {name: pack[name] for name in DESIGN}

    created = await _create_pack(client, normal_user, **DESIGN)
    assert design(created) == DESIGN
    url, headers = f"{PACKS}/{created['id']}", auth_headers(normal_user)

    copied = await client.post(f"{url}/copy", headers=headers)
    assert design(copied.json()) == DESIGN

    # Web bản cũ không gửi ba trường này thì giữ nguyên.
    kept = await client.put(url, json=_pack_body(name="Tên mới"), headers=headers)
    assert design(kept.json()) == DESIGN
    changed = await client.put(url, json=_pack_body(background_motif="none"), headers=headers)
    assert design(changed.json()) == DESIGN | {"background_motif": "none"}

    for bad in ({"preferred_elements": ["hologram"]}, {"background_motif": "stars"}):
        response = await client.put(url, json=_pack_body(**bad), headers=headers)
        assert response.status_code == 422


@pytest.mark.parametrize(
    ("stored", "shown"),
    [(["hologram", "mini_quiz", ["a"]], ["mini_quiz"]), (None, []), (5, [])],
    ids=["unknown", "null", "number"],
)
async def test_unknown_design_values_do_not_break_the_pack_list(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    stored: object,
    shown: list[str],
) -> None:
    slug = (await _create_pack(client, normal_user, **DESIGN))["id"]
    record = await db_session.scalar(
        select(CustomSubjectPack).where(CustomSubjectPack.slug == slug)
    )
    record.preferred_elements = stored
    record.background_motif = "stars"
    await db_session.commit()

    pack = await _listed_pack(client, slug, normal_user)
    assert (pack["preferred_elements"], pack["background_motif"]) == (shown, "none")


@pytest.mark.parametrize("published", [False, True], ids=["private", "public"])
async def test_other_user_cannot_update_or_delete(
    client: httpx.AsyncClient,
    normal_user: User,
    other_user: User,
    admin_user: User,
    published: bool,
) -> None:
    slug = (await _create_pack(client, normal_user))["id"]
    url, headers = f"{PACKS}/{slug}", auth_headers(other_user)
    if published:
        body = _pack_body(is_public=True)
        response = await client.put(url, json=body, headers=auth_headers(admin_user))
        assert response.status_code == 200
        # Bản sao công khai: giáo viên khác thấy được nhưng vẫn không sửa, xóa được.
        slug = response.json()["id"]
        url = f"{PACKS}/{slug}"

    updated = await client.put(url, json=_pack_body(name="Bị ghi đè"), headers=headers)
    assert updated.status_code == 404
    assert (await client.delete(url, headers=headers)).status_code == 404

    assert (await _listed_pack(client, slug, normal_user))["name"] == "Dược lý"


async def test_admin_can_update_and_delete_others_pack(
    client: httpx.AsyncClient, normal_user: User, admin_user: User
) -> None:
    slug = (await _create_pack(client, normal_user))["id"]
    url, headers = f"{PACKS}/{slug}", auth_headers(admin_user)

    updated = await client.put(url, json=_pack_body(name="Admin sửa"), headers=headers)
    assert updated.status_code == 200
    # Gói vẫn thuộc về người tạo.
    mine = await _listed_pack(client, slug, normal_user)
    assert mine["name"] == "Admin sửa" and mine["is_owned"]

    assert (await client.delete(url, headers=headers)).status_code == 204
    assert await _listed_pack(client, slug, normal_user) is None


async def test_admin_publishes_a_copy_and_original_stays_private(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    other_user: User,
    admin_user: User,
) -> None:
    created = await _create_pack(client, normal_user, is_public=True)
    assert not created["is_public"]
    slug = created["id"]
    url = f"{PACKS}/{slug}"

    owner_headers, admin_headers = auth_headers(normal_user), auth_headers(admin_user)

    # Chủ gói không tự công khai được.
    await client.put(url, json=_pack_body(is_public=True), headers=owner_headers)
    assert await _listed_pack(client, slug, other_user) is None

    body = _pack_body(name="Dược lý chung", is_public=True)
    published = await client.put(url, json=body, headers=admin_headers)
    assert published.status_code == 200
    copy_slug = published.json()["id"]
    assert copy_slug != slug
    for viewer in (other_user, None):
        shared = await _listed_pack(client, copy_slug, viewer)
        assert shared["name"] == "Dược lý chung"
        assert shared["is_public"] and not shared["is_owned"]
        assert await _listed_pack(client, slug, viewer) is None
    original = await _listed_pack(client, slug, normal_user)
    assert original["name"] == "Dược lý"
    assert original["is_owned"] and not original["is_public"]
    # Bài giảng đang dùng gói gốc vẫn đọc gói gốc.
    assert (await resolve_subject_pack(db_session, slug, normal_user.id)).id == slug

    # Công khai lần hai không sinh thêm bản, cũng không ghi đè bản đang có.
    again = await client.put(url, json=_pack_body(is_public=True), headers=admin_headers)
    assert again.status_code == 409
    assert copy_slug in again.json()["detail"]

    # Giáo viên sửa rồi xóa gói gốc, bản sao không đổi.
    edited = await client.put(url, json=_pack_body(name="Tên mới"), headers=owner_headers)
    assert edited.json()["name"] == "Tên mới"
    assert (await client.delete(url, headers=owner_headers)).status_code == 204
    assert (await _listed_pack(client, copy_slug, other_user))["name"] == "Dược lý chung"


async def test_admin_update_without_is_public_keeps_visibility(
    client: httpx.AsyncClient, admin_user: User, other_user: User
) -> None:
    slug = (await _create_pack(client, admin_user, is_public=True))["id"]
    url, headers = f"{PACKS}/{slug}", auth_headers(admin_user)

    updated = await client.put(url, json=_pack_body(name="Tên mới"), headers=headers)
    assert updated.json()["is_public"]

    # Gói của Admin thì gỡ và mở lại ngay trên gói đó.
    for is_public in (False, True):
        body = _pack_body(is_public=is_public)
        response = await client.put(url, json=body, headers=headers)
        assert (response.json()["id"], response.json()["is_public"]) == (slug, is_public)
        assert (await _listed_pack(client, slug, other_user) is not None) == is_public


async def test_admin_can_create_public_pack(
    client: httpx.AsyncClient, admin_user: User, other_user: User
) -> None:
    slug = (await _create_pack(client, admin_user, is_public=True))["id"]

    assert (await _listed_pack(client, slug, other_user))["is_public"]


@pytest.mark.parametrize("slug", list(BUILTIN_SUBJECT_PACKS))
async def test_builtin_pack_cannot_be_changed(
    client: httpx.AsyncClient, normal_user: User, admin_user: User, slug: str
) -> None:
    url = f"{PACKS}/{slug}"
    for user in (normal_user, admin_user):
        headers = auth_headers(user)
        assert (await client.put(url, json=_pack_body(), headers=headers)).status_code == 400
        assert (await client.delete(url, headers=headers)).status_code == 400

    assert (await _listed_pack(client, slug))["name"] == BUILTIN_SUBJECT_PACKS[slug].name
