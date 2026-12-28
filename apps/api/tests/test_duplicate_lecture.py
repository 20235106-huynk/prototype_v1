"""Nhân bản bài giảng (PR-FLOW-09)."""

import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest
from botocore.exceptions import ClientError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.storage import S3StorageProvider, get_private_storage
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures.models import Lecture, LectureJob, LectureStatus, RunKind
from app.domains.lectures.source import (
    narration_source_hash,
    outline_source_hash,
    slides_source_hash,
)
from app.media.slide_spec import SlideSpec
from tests.conftest import auth_headers

LECTURES = "/api/v1/lectures"
OUTLINE = [{"title": "Mở đầu", "minutes": 5, "slide_count": 1}]
# Đặt đủ để tính được hash dàn ý trước khi lưu.
_DEFAULTS = {
    "grade_level": "",
    "duration_minutes": 45,
    "teaching_goals": "",
    "objectives": [],
    "subject_pack": "general",
    "language": "vi",
}


def _slide(number: int, **fields: Any) -> dict:
    return {"slide_id": f"s{number}", "slide_number": number, "title": f"Slide {number}"} | fields


def _narrated(number: int, **fields: Any) -> dict:
    """Slide có lời đọc đang khớp với nội dung."""
    slide = _slide(number, narration_script="Lời đọc", **fields)
    return slide | {"narration_source_hash": narration_source_hash(SlideSpec(**slide))}


async def _file(data: bytes, key: str | None = None) -> str:
    key = key or f"lectures/{uuid.uuid4()}/visuals/a.png"
    return await get_private_storage().upload_bytes(key, data)


async def _lecture(db: AsyncSession, user: User, *slides: dict, **fields: Any) -> Lecture:
    deck = {"deck_title": "Bộ", "slides": list(slides or [_slide(1)]), "outline_hash": "abc"}
    fields = {
        "title": "Quang hợp",
        "deck_json": deck,
        "outline_json": OUTLINE,
        "slides_source_hash": slides_source_hash(OUTLINE),
        "status": LectureStatus.SLIDES_READY,
    } | fields
    lecture = Lecture(user_id=user.id, **_DEFAULTS | fields)
    if "outline_source_hash" not in fields:
        lecture.outline_source_hash = outline_source_hash(lecture)
    db.add(lecture)
    await db.commit()
    return lecture


async def _duplicate(client: httpx.AsyncClient, headers: dict, lecture: Lecture) -> dict:
    response = await client.post(f"{LECTURES}/{lecture.id}/duplicate", headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


async def _count(db: AsyncSession, user: User) -> int:
    return await db.scalar(select(func.count()).where(Lecture.user_id == user.id))


async def test_copies_content_but_not_runs_share_or_audio(
    client, db_session, normal_user, user_headers
):
    slide = _narrated(
        1,
        figure={"kind": "function_graph", "expression": "x^2"},
        grounding_status="grounded",
        previous_slide={"title": "Cũ"},
        audio_key="lectures/x/audio/s1.mp3",
        audio_hash="h",
    )
    source = await _lecture(
        db_session,
        normal_user,
        slide,
        teaching_goals="Hiểu bài",
        objectives=["Nêu được"],
        source_page_start=2,
        source_page_end=4,
        include_images=False,
        render_options={"slide": {"target_slide_count": 7}},
        deck_previous_json={"deck_title": "Trước", "slides": [_slide(1)]},
        content_version=9,
        share_token=uuid.uuid4().hex,
    )
    # Bài gốc đang chạy AI vẫn nhân bản được.
    db_session.add(
        LectureJob(lecture_id=source.id, user_id=normal_user.id, kind=RunKind.SLIDES)
    )
    await db_session.commit()

    body = await _duplicate(client, user_headers, source)

    assert body["id"] != str(source.id)
    assert body["source_lecture_id"] == str(source.id)
    assert body["title"] == "Quang hợp (bản sao)"
    assert body["status"] == "slides_ready"
    assert body["outline"][0]["title"] == "Mở đầu"
    assert (body["teaching_goals"], body["objectives"]) == ("Hiểu bài", ["Nêu được"])
    assert (body["source_page_start"], body["source_page_end"]) == (2, 4)
    assert body["include_images"] is False
    assert body["render_options"]["slide"]["target_slide_count"] == 7
    assert body["content_version"] == 1
    assert body["share_token"] is None
    assert body["has_previous_deck"] is False
    assert body["active_run"] is None
    assert body["latest_video"] is None
    assert body["deck"]["outline_hash"] == "abc"
    copied = body["deck"]["slides"][0]
    assert copied["slide_id"] == "s1"
    assert copied["narration_script"] == "Lời đọc"
    assert copied["figure"]["expression"] == "x^2"
    assert copied["grounding_status"] == "grounded"
    assert [copied[k] for k in ("previous_slide", "audio_key", "audio_hash", "audio_url")] == [
        None
    ] * 4
    jobs = select(func.count()).where(LectureJob.lecture_id == uuid.UUID(body["id"]))
    assert await db_session.scalar(jobs) == 0
    charged = select(func.count()).where(CreditTransaction.user_id == normal_user.id)
    assert await db_session.scalar(charged) == 0
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == 30


async def test_images_survive_deleting_the_original(
    client, db_session, normal_user, user_headers
):
    shared = await _file(b"chung")
    # Hai file khác nhau trùng tên, không nằm trong thư mục bài.
    first = await _file(b"mot", f"materials/{uuid.uuid4()}/a.png")
    second = await _file(b"hai", f"materials/{uuid.uuid4()}/a.png")
    keys = [shared, shared, first, second]
    source = await _lecture(
        db_session, normal_user, *(_slide(i, image_key=k) for i, k in enumerate(keys, 1))
    )

    body = await _duplicate(client, user_headers, source)

    copied = [slide["image_key"] for slide in body["deck"]["slides"]]
    assert all(key.startswith(f"lectures/{body['id']}/visuals/") for key in copied)
    assert copied[0] == copied[1]
    assert len(set(copied)) == 3

    await db_session.execute(delete(Lecture).where(Lecture.id == source.id))
    await db_session.commit()
    for key in (shared, first, second):
        (Path(settings.LOCAL_PRIVATE_STORAGE_DIR) / key).unlink()

    after = (await client.get(f"{LECTURES}/{body['id']}", headers=user_headers)).json()
    assert [slide["image_key"] for slide in after["deck"]["slides"]] == copied
    contents = [await get_private_storage().download_bytes(key) for key in copied]
    assert contents == [b"chung", b"chung", b"mot", b"hai"]


async def test_editing_the_original_leaves_the_copy_alone(
    client, db_session, normal_user, user_headers
):
    source = await _lecture(db_session, normal_user, _slide(1))
    body = await _duplicate(client, user_headers, source)

    response = await client.patch(
        f"{LECTURES}/{source.id}",
        headers=user_headers,
        json={"title": "Đổi tên", "content_version": 1},
    )
    assert response.status_code == 200, response.text
    deck = source.deck_json | {"slides": [_slide(1, title="Đã sửa")]}
    source.deck_json = deck
    await db_session.commit()

    after = (await client.get(f"{LECTURES}/{body['id']}", headers=user_headers)).json()
    assert after["title"] == "Quang hợp (bản sao)"
    assert after["deck"]["slides"][0]["title"] == "Slide 1"


async def test_missing_image_becomes_a_placeholder(client, db_session, normal_user, user_headers):
    gone = f"lectures/{uuid.uuid4()}/visuals/gone.png"
    kept = await _file(b"con")
    source = await _lecture(
        db_session,
        normal_user,
        _narrated(1, layout="visual_focus", image_key=gone, image_source="ai"),
        _slide(2, image_key=gone, image_source="ai", image_hint="Lá"),
        _slide(3, image_key=kept, image_source="teacher"),
    )

    body = await _duplicate(client, user_headers, source)

    one, two, three = body["deck"]["slides"]
    assert (one["image_key"], one["image_source"], one["image_hint"]) == (None, None, "Slide 1")
    assert (two["image_key"], two["image_hint"]) == (None, "Lá")
    assert three["image_source"] == "teacher" and three["image_key"]
    assert body["stale_narration_slide_ids"] == []


async def test_storage_failure_leaves_no_half_copy(
    client, db_session, normal_user, user_headers, monkeypatch
):
    source = await _lecture(db_session, normal_user, _slide(1, image_key=await _file(b"a")))

    async def broken(source_key: str, target_key: str) -> str:
        # Không được giữ giao dịch DB trong lúc chờ kho file.
        assert not db_session.in_transaction()
        raise OSError("kho file hỏng")

    monkeypatch.setattr(get_private_storage(), "copy_key", broken)
    # Để request đọc lại từ DB như thật; không thì session của test đã có sẵn đối tượng.
    db_session.expunge_all()
    with pytest.raises(OSError):
        await client.post(f"{LECTURES}/{source.id}/duplicate", headers=user_headers)

    assert await _count(db_session, normal_user) == 1


@pytest.mark.parametrize("outdated", [False, True])
async def test_outdated_flags_follow_the_original(
    client, db_session, normal_user, user_headers, outdated
):
    fields = {"slides_source_hash": "cu"} if outdated else {}
    source = await _lecture(db_session, normal_user, **fields)
    if outdated:
        # Dàn ý soạn khi bài còn mang đúng tên mà bản sao sẽ nhận: bản sao vẫn phải là cũ.
        source.title = "Quang hợp (bản sao)"
        source.outline_source_hash = outline_source_hash(source)
        source.title = "Quang hợp"
        await db_session.commit()

    body = await _duplicate(client, user_headers, source)

    assert body["outline_outdated"] is outdated
    assert body["slides_outdated"] is outdated


async def test_narration_stays_fresh_or_stale(client, db_session, normal_user, user_headers):
    key = await _file(b"hinh")
    source = await _lecture(
        db_session,
        normal_user,
        _narrated(1, layout="visual_focus", image_key=key),
        _narrated(2, layout="image_split", image_key=key) | {"title": "Đã sửa"},
        # Lời đọc viết lúc chưa có hình, sau đó thêm hình mà file đã mất.
        _narrated(3, layout="visual_focus")
        | {"image_key": "lectures/x/visuals/mat.png", "image_hint": "Lá"},
    )

    body = await _duplicate(client, user_headers, source)

    assert body["stale_narration_slide_ids"] == ["s2", "s3"]


async def test_long_title_keeps_the_suffix(client, db_session, normal_user, user_headers):
    source = await _lecture(db_session, normal_user, title="a" * 200)

    body = await _duplicate(client, user_headers, source)

    assert body["title"] == "a" * 190 + " (bản sao)"


async def test_only_the_owner_can_duplicate(client, db_session, normal_user, admin_user):
    source = await _lecture(db_session, normal_user)
    other = User(email=f"{uuid.uuid4()}@example.com", hashed_password="x", credit_balance=0)
    db_session.add(other)
    await db_session.commit()

    for user in (other, admin_user):
        response = await client.post(
            f"{LECTURES}/{source.id}/duplicate", headers=auth_headers(user)
        )
        assert response.status_code == 404
        assert await _count(db_session, user) == 0
    assert await _count(db_session, normal_user) == 1


@pytest.mark.parametrize(
    ("code", "expected"), [("NoSuchKey", FileNotFoundError), ("AccessDenied", ClientError)]
)
async def test_s3_copy_reports_a_missing_source(monkeypatch, code, expected):
    class Client:
        async def __aenter__(self) -> "Client":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

        async def copy_object(self, **_: object) -> None:
            raise ClientError({"Error": {"Code": code}}, "CopyObject")

    provider = S3StorageProvider()
    monkeypatch.setattr(provider._session, "client", lambda **_: Client())

    with pytest.raises(expected):
        await provider.copy_key("a", "b")
