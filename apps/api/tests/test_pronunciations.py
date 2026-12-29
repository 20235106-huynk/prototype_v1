"""Kiểm thử nghiệm thu cho danh sách cách đọc của giáo viên (pipe16-core / PR-PIPE-16)."""

import asyncio
import unicodedata
import uuid
from collections.abc import AsyncGenerator, Callable
from pathlib import Path

import asyncpg
import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, make_url, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User, UserRole
from app.domains.pronunciations import schemas as pronunciation_schemas
from app.domains.pronunciations.models import Pronunciation
from app.domains.pronunciations.text import (
    PronunciationEntry,
    apply_pronunciations,
    find_unusual_terms,
    is_all_caps_term,
    normalize_reading,
    normalize_term,
    term_lookup_key,
)
from tests.conftest import auth_headers

API = "/api/v1/pronunciations"
API_DIR = Path(__file__).resolve().parents[1]
BEFORE_PRONUNCIATIONS = "0012_visual_elements"
PRONUNCIATIONS_REVISION = "0013_pronunciations"


async def _add_teacher(db: AsyncSession, role: UserRole = UserRole.USER) -> User:
    user = User(
        email=f"{uuid.uuid4()}@example.com",
        hashed_password="not-a-real-hash",
        role=role,
        credit_balance=30,
    )
    db.add(user)
    await db.commit()
    return user


# --- Hàm thuần: chuẩn hóa và khóa tra cứu ---


def test_normalize_term_and_reading_collapse_whitespace_and_nfc():
    # Dạng NFD (tách dấu) phải gom về NFC và bỏ khoảng trắng thừa.
    nfd_term = unicodedata.normalize("NFD", "  Hóa   học  \t hữu cơ ")
    assert normalize_term(nfd_term) == "Hóa học hữu cơ"
    assert unicodedata.is_normalized("NFC", normalize_term(nfd_term))

    nfd_reading = unicodedata.normalize("NFD", "  thai-la-cô-ít \n ")
    assert normalize_reading(nfd_reading) == "thai-la-cô-ít"
    assert normalize_reading("   \t\n ") is None
    assert normalize_reading("") is None
    assert normalize_reading(None) is None


def test_all_caps_detection_and_lookup_key():
    assert is_all_caps_term("ADN") is True
    assert is_all_caps_term("ATP") is True
    assert is_all_caps_term("CO₂") is True
    assert is_all_caps_term("C#") is True
    assert is_all_caps_term("Python") is False
    assert is_all_caps_term("mRNA") is False
    assert is_all_caps_term("DNA polymerase") is False
    assert is_all_caps_term("20%") is False

    # Mục không viết hoa toàn bộ gộp khóa không phân biệt hoa thường; viết hoa toàn bộ giữ nguyên.
    assert term_lookup_key("  Python ") == term_lookup_key("python")
    assert term_lookup_key("ADN") == "ADN"
    assert term_lookup_key("ADN") != term_lookup_key("adn")


# --- Hàm thuần: thay chữ (apply_pronunciations) ---


def test_apply_replaces_whole_words_and_prefers_longer_phrases():
    entries = [
        PronunciationEntry("DNA", "đi-en-ây"),
        PronunciationEntry("DNA polymerase", "đi-en-ây pô-li-me-ra-zơ"),
        PronunciationEntry("machine", "mơ-sin"),
        PronunciationEntry("machine learning", "mơ-sin lơ-ning"),
    ]
    text = "Enzym DNA polymerase tổng hợp DNA trong bài machine learning và machine."
    expected = (
        "Enzym đi-en-ây pô-li-me-ra-zơ tổng hợp đi-en-ây trong bài mơ-sin lơ-ning và mơ-sin."
    )
    assert apply_pronunciations(text, entries) == expected


def test_apply_is_single_pass_and_does_not_resubstitute():
    entries = [
        PronunciationEntry("AI", "ây-ai"),
        PronunciationEntry("ai", "người nào"),
        PronunciationEntry("alpha", "beta"),
        PronunciationEntry("beta", "gamma"),
    ]
    # Chữ vừa thay ("ây-ai", "beta") không bị thay tiếp lần hai.
    assert apply_pronunciations("AI hỏi ai, alpha rồi beta.", entries) == (
        "ây-ai hỏi người nào, beta rồi gamma."
    )


def test_apply_all_caps_is_case_sensitive_and_others_are_case_insensitive():
    entries = [
        PronunciationEntry("ADN", "a-đê-en"),
        PronunciationEntry("Python", "pai-thơn"),
    ]
    text = "ADN khác adn và Adn. Học Python, python và PYTHON."
    assert apply_pronunciations(text, entries) == (
        "a-đê-en khác adn và Adn. Học pai-thơn, pai-thơn và pai-thơn."
    )


def test_apply_respects_vietnamese_boundaries_and_special_symbols():
    entries = [
        PronunciationEntry("an", "a-nờ"),
        PronunciationEntry("CO", "xê-ô"),
        PronunciationEntry("CO₂", "xê-ô-hai"),
        PronunciationEntry("C#", "xi-thăng"),
        PronunciationEntry("20%", "hai mươi phần trăm"),
    ]
    # "an" không khớp trong "bạn", "đang", "ăn", "tán"; "CO" không khớp trong "CO₂".
    text = "Các bạn đang ăn an toàn. Khí CO và CO₂ khác HCO₂. Dùng C#, (C#), C#a và tăng 20%."
    expected = (
        "Các bạn đang ăn a-nờ toàn. Khí xê-ô và xê-ô-hai khác HCO₂."
        " Dùng xi-thăng, (xi-thăng), C#a và tăng hai mươi phần trăm."
    )
    assert apply_pronunciations(text, entries) == expected


def test_apply_handles_nfd_text_null_readings_and_empty_inputs():
    # Dữ liệu cũ ở dạng NFD phải khớp với mục NFC mà không làm rách chữ có dấu.
    entries = [
        PronunciationEntry("Hóa", "hoá-mẫu"),
        PronunciationEntry("DNA", "đi-en-ây"),
        PronunciationEntry("DNA polymerase", None),
        PronunciationEntry("Python", None),
    ]
    nfd_text = unicodedata.normalize("NFD", "Môn Hóa dạy DNA polymerase, DNA và Python.")
    assert apply_pronunciations(nfd_text, entries) == (
        "Môn hoá-mẫu dạy DNA polymerase, đi-en-ây và Python."
    )
    assert apply_pronunciations("", entries) == ""
    assert apply_pronunciations("İ", [PronunciationEntry("i", "i ngắn")]) in ("İ", "i ngắn")
    assert apply_pronunciations("Giữ nguyên nội dung cũ.", []) == "Giữ nguyên nội dung cũ."


# --- Hàm thuần: tìm từ dễ đọc sai (find_unusual_terms) ---


def test_find_unusual_terms_detects_acronyms_and_foreign_words_in_order():
    text = (
        "Trong tế bào, ADN và mRNA tham gia tổng hợp protein ở thylakoid. "
        "Lập trình Python, C#, CO₂ rồi lại nhắc python và ADN."
    )
    assert find_unusual_terms(text) == [
        "ADN",
        "mRNA",
        "protein",
        "thylakoid",
        "Python",
        "C#",
        "CO₂",
    ]


def test_find_unusual_terms_ignores_valid_vietnamese_syllables():
    text = (
        "Giáo viên giảng bài Quang hợp, nghiên cứu nước, giường, giếng, quý, khuỷu, "
        "quả quýt, hòa bình, hoà hợp, hóa học, hoá trị, nguyên tử, phương trình, Việt Nam. "
        "Điểm A, B đạt 100% và 9,8 điểm."
    )
    assert find_unusual_terms(text) == []


def test_find_unusual_terms_catches_short_english_and_untoned_closed_syllables():
    text = "Chạy code trên slide, cài app, đẩy git và lưu file pdf."
    found = find_unusual_terms(text)
    assert found == ["code", "slide", "app", "git", "file", "pdf"]


def test_find_unusual_terms_skips_known_entries_including_null_and_phrases():
    known = [
        PronunciationEntry("ADN", None),  # đã bấm "Đọc đúng rồi"
        PronunciationEntry("python", "pai-thơn"),
        PronunciationEntry("machine learning", "mơ-sin lơ-ning"),
    ]
    text = (
        "ADN và Python dùng trong machine learning. "
        "Còn ATP, thylakoid và learning riêng lẻ thì chưa kiểm tra."
    )
    assert find_unusual_terms(text, known) == ["ATP", "thylakoid", "learning"]

    # Mục viết hoa toàn bộ trong danh sách không che từ viết thường.
    assert find_unusual_terms("ATP khác atp", [PronunciationEntry("ATP", None)]) == ["atp"]


def test_find_unusual_terms_handles_nfd_and_empty_text():
    nfd_text = unicodedata.normalize("NFD", "Học sinh nghiên cứu quang hợp và enzyme.")
    assert find_unusual_terms(nfd_text) == ["enzyme"]
    assert find_unusual_terms("") == []


# --- API CRUD, quyền sở hữu và kiểm tra dữ liệu ---


async def test_api_requires_login(client: httpx.AsyncClient):
    missing = uuid.uuid4()
    assert (await client.get(API)).status_code == 401
    assert (await client.post(API, json={"term": "ADN", "reading": "a-đê-en"})).status_code == 401
    assert (await client.patch(f"{API}/{missing}", json={"reading": "mới"})).status_code == 401
    assert (await client.delete(f"{API}/{missing}")).status_code == 401


async def test_crud_normalizes_supports_null_reading_and_prevents_duplicates(
    client: httpx.AsyncClient, user_headers: dict[str, str]
):
    # Tài khoản mới chưa có mục nào.
    empty = await client.get(API, headers=user_headers)
    assert empty.status_code == 200
    assert empty.json() == []

    # Tạo mới kèm khoảng trắng thừa và dấu NFD.
    nfd_term = unicodedata.normalize("NFD", "  Hóa   học  ")
    created = await client.post(
        API,
        headers=user_headers,
        json={"term": nfd_term, "reading": "  hoá   học  "},
    )
    assert created.status_code == 201, created.text
    first = created.json()
    assert first["term"] == "Hóa học"
    assert first["reading"] == "hoá học"

    # Thêm mục "Đọc đúng rồi" (reading=None hoặc chuỗi trắng đều lưu thành null).
    ok_word = await client.post(
        API,
        headers=user_headers,
        json={"term": "ADN", "reading": "   "},
    )
    assert ok_word.status_code == 201
    assert ok_word.json()["reading"] is None

    # Trùng từ (khác hoa thường với mục không viết hoa toàn bộ, hoặc trùng NFD) → 409.
    dup_ci = await client.post(
        API,
        headers=user_headers,
        json={"term": "hóa học", "reading": "khác"},
    )
    assert dup_ci.status_code == 409

    dup_caps = await client.post(
        API,
        headers=user_headers,
        json={"term": "ADN", "reading": "a-đê-en"},
    )
    assert dup_caps.status_code == 409

    # Xem danh sách: thấy đủ 2 mục.
    listed = await client.get(API, headers=user_headers)
    assert listed.status_code == 200
    assert {item["term"] for item in listed.json()} == {"Hóa học", "ADN"}

    # Sửa riêng term không làm mất reading đang có.
    renamed = await client.patch(
        f"{API}/{first['id']}",
        headers=user_headers,
        json={"term": "  Hóa học hữu cơ "},
    )
    assert renamed.status_code == 200
    assert renamed.json()["term"] == "Hóa học hữu cơ"
    assert renamed.json()["reading"] == "hoá học"

    # Đổi sang "Đọc đúng rồi" bằng reading=null.
    cleared = await client.patch(
        f"{API}/{first['id']}",
        headers=user_headers,
        json={"reading": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["reading"] is None

    # Đổi term sang một từ đã tồn tại của chính mình → 409.
    conflict = await client.patch(
        f"{API}/{first['id']}",
        headers=user_headers,
        json={"term": "ADN"},
    )
    assert conflict.status_code == 409

    # Xóa xong thì không còn trong danh sách; xóa lại trả 404.
    deleted = await client.delete(f"{API}/{first['id']}", headers=user_headers)
    assert deleted.status_code == 204
    assert (await client.delete(f"{API}/{first['id']}", headers=user_headers)).status_code == 404

    remaining = await client.get(API, headers=user_headers)
    assert [item["term"] for item in remaining.json()] == ["ADN"]


async def test_isolation_between_users_and_admin_returns_404(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    user_headers: dict[str, str],
    admin_headers: dict[str, str],
):
    other = await _add_teacher(db_session)
    other_headers = auth_headers(other)

    created = await client.post(
        API,
        headers=user_headers,
        json={"term": "thylakoid", "reading": "thai-la-cô-ít"},
    )
    assert created.status_code == 201
    entry_id = created.json()["id"]

    # Người khác (kể cả Admin) không thấy danh sách của tài khoản này và nhận 404 khi sửa/xóa.
    for headers in (other_headers, admin_headers):
        assert (await client.get(API, headers=headers)).json() == []
        assert (
            await client.patch(f"{API}/{entry_id}", headers=headers, json={"reading": "lậu"})
        ).status_code == 404
        assert (await client.delete(f"{API}/{entry_id}", headers=headers)).status_code == 404

    # Người khác vẫn được thêm trùng từ đó vào danh sách riêng của mình.
    same_term_other = await client.post(
        API,
        headers=other_headers,
        json={"term": "thylakoid", "reading": "ti-la-cô-ít"},
    )
    assert same_term_other.status_code == 201


async def test_validation_limits_length_and_max_entries_per_user(
    client: httpx.AsyncClient,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
):
    # Từ rỗng hoặc toàn khoảng trắng → 422.
    assert (await client.post(API, headers=user_headers, json={"term": "   "})).status_code == 422

    # Vượt độ dài term hoặc reading → 422.
    too_long_term = "a" * (pronunciation_schemas.MAX_TERM_LENGTH + 1)
    assert (
        await client.post(API, headers=user_headers, json={"term": too_long_term})
    ).status_code == 422

    too_long_reading = "b" * (pronunciation_schemas.MAX_READING_LENGTH + 1)
    assert (
        await client.post(
            API, headers=user_headers, json={"term": "Python", "reading": too_long_reading}
        )
    ).status_code == 422

    # Giới hạn số dòng mỗi tài khoản.
    monkeypatch.setattr(pronunciation_schemas, "MAX_PRONUNCIATIONS_PER_USER", 2)
    first = await client.post(API, headers=user_headers, json={"term": "ADN", "reading": "a-đê-en"})
    assert first.status_code == 201
    assert (
        await client.post(API, headers=user_headers, json={"term": "ATP", "reading": "a-tê-pê"})
    ).status_code == 201
    over_limit = await client.post(
        API, headers=user_headers, json={"term": "ARN", "reading": "a-rờ-en"}
    )
    assert over_limit.status_code == 422

    # PATCH đặt term thành null hoặc chuỗi trắng → 422.
    entry_id = first.json()["id"]
    assert (
        await client.patch(f"{API}/{entry_id}", headers=user_headers, json={"term": None})
    ).status_code == 422
    assert (
        await client.patch(f"{API}/{entry_id}", headers=user_headers, json={"term": "  "})
    ).status_code == 422


async def test_deleting_user_cascades_pronunciations(db_session: AsyncSession):
    teacher = await _add_teacher(db_session)
    db_session.add(
        Pronunciation(
            user_id=teacher.id,
            term="CO₂",
            term_key=term_lookup_key("CO₂"),
            reading="xê-ô-hai",
        )
    )
    await db_session.commit()

    await db_session.execute(delete(User).where(User.id == teacher.id))
    await db_session.commit()

    remaining = await db_session.scalars(
        select(Pronunciation).where(Pronunciation.user_id == teacher.id)
    )
    assert list(remaining) == []


# --- Migration 0013_pronunciations hai chiều với dữ liệu user cũ ---


async def _alembic(run: Callable[..., None], *args: str) -> None:
    config = Config()
    config.set_main_option("script_location", str(API_DIR / "alembic"))
    await asyncio.to_thread(run, config, *args)


@pytest.fixture
async def empty_database_url(monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[str, None]:
    url = make_url(settings.DATABASE_URL)
    name = f"migration_pronunciations_{uuid.uuid4().hex}"
    server = await asyncpg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False)
    )
    await server.execute(f"CREATE DATABASE {name}")
    temporary_url = url.set(database=name).render_as_string(hide_password=False)
    monkeypatch.setattr(settings, "DATABASE_URL", temporary_url)
    try:
        yield temporary_url
    finally:
        await server.execute(f"DROP DATABASE {name} WITH (FORCE)")
        await server.close()


async def test_migration_0013_pronunciations_both_ways_with_existing_user(empty_database_url: str):
    user_id = uuid.uuid4()
    url = make_url(empty_database_url).set(drivername="postgresql").render_as_string(
        hide_password=False
    )

    await _alembic(command.upgrade, BEFORE_PRONUNCIATIONS)
    db = await asyncpg.connect(url)
    await db.execute(
        "INSERT INTO users (id, email, hashed_password, credit_balance, created_at, updated_at)"
        " VALUES ($1, 'old-teacher@example.com', 'not-a-real-hash', 30, now(), now())",
        user_id,
    )
    await db.close()

    await _alembic(command.upgrade, PRONUNCIATIONS_REVISION)
    db = await asyncpg.connect(url)
    assert await db.fetchval("SELECT to_regclass('pronunciations')") == "pronunciations"
    await db.execute(
        "INSERT INTO pronunciations (id, user_id, term, term_key, reading, created_at, updated_at)"
        " VALUES ($1, $2, 'ADN', 'ADN', 'a-đê-en', now(), now())",
        uuid.uuid4(),
        user_id,
    )
    # Xóa user phải tự xóa dòng trong pronunciations (ON DELETE CASCADE).
    await db.execute("DELETE FROM users WHERE id = $1", user_id)
    assert await db.fetchval("SELECT count(*) FROM pronunciations") == 0
    await db.close()

    await _alembic(command.downgrade, "-1")
    db = await asyncpg.connect(url)
    assert await db.fetchval("SELECT to_regclass('pronunciations')") is None
    await db.close()

    await _alembic(command.upgrade, "head")
    await _alembic(command.check)
    db = await asyncpg.connect(url)
    assert await db.fetchval("SELECT to_regclass('pronunciations')") == "pronunciations"
    await db.close()
