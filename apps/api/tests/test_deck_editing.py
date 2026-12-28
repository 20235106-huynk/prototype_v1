"""Lưu slide, khôi phục và soạn lại một slide (PR-FLOW-05)."""

import json
import uuid
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from openai.resources.chat.completions import AsyncCompletions
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import deck_editing, runs
from app.domains.lectures.composer import UNCHECKED_ISSUE, LectureComposer
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.schemas import SaveDeckRequest
from app.domains.lectures.source import narration_source_hash, slides_source_hash
from app.media.slide_renderer import SlideRenderer
from app.media.slide_spec import SlideDeckSpec, SlideSpec
from app.workers.runs import slide_rewrite as worker
from tests.conftest import auth_headers, signed_key
from tests.test_outline_flow import (  # noqa: F401 (events, sessions là fixture)
    LECTURES,
    Events,
    Sessions,
    _committed_lecture,
    _material,
    _reload,
    events,
    sessions,
)

OUTLINE = [{"title": "Phần", "minutes": 10, "slide_count": 3}]
CLIENT_FIELDS = (
    "slide_id layout title subtitle bloom_level bullets left_column right_column formula_latex "
    "code_block code_language callout image_prompt image_hint elements speaker_notes "
    "narration_script teacher_reviewed"
).split()
FIGURE = {"kind": "function_graph", "expression": "x^2", "x_min": -3, "x_max": 3}


def _slide(number: int, **fields: Any) -> SlideSpec:
    data = {
        "slide_id": f"s{number}",
        "slide_number": number,
        "title": f"Slide {number}",
        "bullets": [f"Ý {number}"],
        "speaker_notes": "Ghi chú",
        "grounding_status": "grounded",
        "source_section_ids": ["sec_01"],
    }
    return SlideSpec(**data | fields)


def _deck(*slides: SlideSpec, title: str = "Bộ slide", outline_hash: str | None = None) -> dict:
    return SlideDeckSpec(
        deck_title=title,
        slides=list(slides) or [_slide(1), _slide(2), _slide(3)],
        outline_hash=outline_hash or slides_source_hash(OUTLINE),
    ).model_dump(mode="json")


def _rich_slide(number: int, **fields: Any) -> SlideSpec:
    """Slide có đủ thứ máy chủ phải giữ."""
    slide = _slide(
        number,
        image_key=f"lectures/x/visuals/{number}.png",
        image_source="ai",
        audio_key=f"lectures/x/audio/{number}.mp3",
        audio_hash="h",
        narration_script="Lời đọc cũ",
        grounding_status="needs_review",
        grounding_issues=["Số liệu lạ"],
        source_citations=["sec_01 (Trang 1): Trang 1"],
        previous_slide={"slide_id": f"s{number}", "slide_number": number, "title": "Bản cũ"},
        estimated_duration_sec=20,
        **fields,
    )
    slide.narration_source_hash = narration_source_hash(slide)
    return slide


async def _lecture(db: AsyncSession, user: User, deck: dict | None = None, **fields: Any) -> Lecture:
    data = {
        "title": "Quang hợp",
        "deck_json": deck or _deck(),
        "status": LectureStatus.SLIDES_READY,
        "outline_json": OUTLINE,
        "slides_source_hash": slides_source_hash(OUTLINE),
    }
    lecture = Lecture(user_id=user.id, **data | fields)
    db.add(lecture)
    await db.commit()
    # Route dùng chung session với test nên lấy lại đúng object này; phải nạp sẵn jobs.
    await db.refresh(lecture, ["jobs"])
    return lecture


async def _get(client: httpx.AsyncClient, headers: dict, lecture_id: uuid.UUID) -> dict:
    response = await client.get(f"{LECTURES}/{lecture_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _payload(detail: dict, **fields: Any) -> dict:
    """Đúng như web gửi (save-payload.ts)."""
    return {
        "content_version": detail["content_version"],
        "deck_title": detail["deck"]["deck_title"],
        "theme_name": detail["deck"]["theme"]["name"],
        "slides": [{k: s[k] for k in CLIENT_FIELDS} for s in detail["deck"]["slides"]],
    } | fields


async def _save(
    client: httpx.AsyncClient, headers: dict, detail: dict, payload: dict
) -> httpx.Response:
    return await client.patch(f"{LECTURES}/{detail['id']}/deck", headers=headers, json=payload)


async def _saved(client: httpx.AsyncClient, headers: dict, detail: dict, payload: dict) -> dict:
    response = await _save(client, headers, detail, payload)
    assert response.status_code == 200, response.text
    return response.json()


async def _active_run(
    db: AsyncSession, lecture: Lecture, kind: RunKind, targets: list[str] | None = None
) -> LectureJob:
    job = LectureJob(
        lecture_id=lecture.id,
        user_id=lecture.user_id,
        kind=kind,
        status=LectureJobStatus.QUEUED,
        target_slide_ids=targets,
    )
    db.add(job)
    await db.commit()
    return job


def _detail_of(response: httpx.Response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


# --- Lưu -----------------------------------------------------------------------------------------


async def test_save_keeps_server_fields_and_ignores_client_media(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user, _deck(_rich_slide(1), _slide(2)))
    before = lecture.deck_json["slides"][0]
    detail = await _get(client, user_headers, lecture.id)
    payload = _payload(detail, deck_title="Tên mới", theme_name=None)
    internal = "http://169.254.169.254/latest/meta-data"
    payload["slides"][0] |= {
        "image_url": internal,
        "audio_url": internal,
        "image_key": "lectures/other/secret.png",
        "grounding_status": "grounded",
        "figure": FIGURE,
    }
    new = {"slide_id": None, "title": "Slide tự thêm"}
    payload["slides"] = [payload["slides"][1], new, payload["slides"][0]]

    saved = await _saved(client, user_headers, detail, payload)

    await db_session.refresh(lecture)
    stored = lecture.deck_json["slides"]
    assert internal not in json.dumps(lecture.deck_json)
    assert stored[2] == before | {"slide_number": 3}
    assert [s["slide_number"] for s in stored] == [1, 2, 3]
    assert [stored[0]["slide_id"], stored[2]["slide_id"]] == ["s2", "s1"]
    added = stored[1]
    assert added["slide_id"] not in ("s1", "s2", None)
    assert (added["grounding_status"], added["teacher_edited"]) == ("manual", False)
    assert lecture.deck_json["deck_title"] == "Tên mới"
    assert lecture.deck_json["theme"] == detail["deck"]["theme"]
    assert lecture.deck_json["outline_hash"] == slides_source_hash(OUTLINE)
    assert saved["content_version"] == detail["content_version"] + 1 == lecture.content_version
    assert saved["slides_outdated"] is False
    # URL chỉ có ở bản trả về, không nằm trong database.
    assert signed_key(saved["deck"]["slides"][2]["image_url"]) == stored[2]["image_key"]
    assert all(s["image_url"] is None and s["audio_url"] is None for s in stored)

    themed = await _saved(client, user_headers, saved, _payload(saved, theme_name="modern_light"))
    assert themed["deck"]["theme"]["name"] == "modern_light"


async def test_saving_keeps_elements_and_motif(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    alert = {
        "type": "pitfall_alert",
        "title": "Đơn vị",
        "mistake": "Quên đổi đơn vị",
        "fix": "Đổi về SI",
    }
    deck = _deck(_slide(1, elements=[alert]), _slide(2, elements=[alert]))
    deck["background_motif"] = "blueprint_grid"
    lecture = await _lecture(db_session, normal_user, deck)
    detail = await _get(client, user_headers, lecture.id)
    stored = detail["deck"]["slides"][0]["elements"]
    assert stored[0]["mistake"] == alert["mistake"]

    # Web gửi lại nguyên các khối; web bản cũ không gửi trường này.
    payload = _payload(detail)
    del payload["slides"][1]["elements"]
    saved = await _saved(client, user_headers, detail, payload)
    assert saved["deck"]["background_motif"] == "blueprint_grid"
    assert [s["elements"] for s in saved["deck"]["slides"]] == [stored, stored]
    assert [s["teacher_edited"] for s in saved["deck"]["slides"]] == [False, False]

    payload = _payload(saved)
    payload["slides"][0]["elements"] = [alert | {"mistake": "Quên điều kiện xác định"}]
    payload["slides"][1]["elements"] = []
    edited = (await _saved(client, user_headers, saved, payload))["deck"]["slides"]
    assert edited[0]["elements"][0]["mistake"] == "Quên điều kiện xác định"
    assert edited[1]["elements"] == []
    assert [s["teacher_edited"] for s in edited] == [True, True]


async def test_editing_marks_teacher_edited_but_keeps_warning(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    deck = _deck(
        _slide(1, grounding_status="needs_review", grounding_issues=["Số liệu lạ"]),
        _slide(2, bullets=["Ý 2", "  "], subtitle=None),
    )
    lecture = await _lecture(db_session, normal_user, deck)
    detail = await _get(client, user_headers, lecture.id)

    payload = _payload(detail)
    payload["slides"][0] |= {"bullets": ["Ý 1 đã sửa chính tả"], "teacher_reviewed": True}
    # Gợi ý hình, ô trống và dòng trống web tự bỏ không tính là sửa nội dung.
    payload["slides"][1] |= {"image_hint": "Vẽ lá cây", "bullets": ["Ý 2"], "subtitle": ""}
    saved = await _saved(client, user_headers, detail, payload)

    first, second = saved["deck"]["slides"]
    assert (first["teacher_edited"], first["teacher_reviewed"]) == (True, True)
    assert (first["grounding_status"], first["grounding_issues"]) == (
        "needs_review",
        ["Số liệu lạ"],
    )
    assert second["teacher_edited"] is False

    payload = _payload(saved)
    payload["slides"][0]["speaker_notes"] = "Ghi chú khác"
    again = await _saved(client, user_headers, saved, payload)
    assert again["deck"]["slides"][0]["teacher_reviewed"] is True


async def test_twenty_saves_create_no_run_and_no_charge(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)
    detail = await _get(client, user_headers, lecture.id)

    for number in range(20):
        payload = _payload(detail)
        payload["slides"][0]["title"] = f"Lần {number}"
        detail = await _saved(client, user_headers, detail, payload)

    assert detail["content_version"] == 21
    jobs = await db_session.scalars(select(LectureJob).where(LectureJob.lecture_id == lecture.id))
    charges = await db_session.scalars(
        select(CreditTransaction).where(CreditTransaction.user_id == normal_user.id)
    )
    assert (jobs.all(), charges.all()) == ([], [])
    assert normal_user.credit_balance == 30


async def test_save_rejects_bad_requests(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    admin_user: User,
):
    lecture = await _lecture(db_session, normal_user)
    detail = await _get(client, user_headers, lecture.id)
    first = _payload(detail)["slides"][0]

    for slides in (
        [first, first],
        [first | {"slide_id": "không có"}],
        [first | {"slide_id": ""}],
        [first | {"slide_id": "x" * 65}],
        [first | {"slide_id": None}] * (settings.MAX_DECK_SLIDES + 1),
        [],
    ):
        response = await _save(client, user_headers, detail, _payload(detail, slides=slides))
        assert response.status_code == 422, response.text

    stale = await _save(client, user_headers, detail, _payload(detail, content_version=0))
    assert _detail_of(stale) == (409, "version_conflict")
    other = await _save(client, auth_headers(admin_user), detail, _payload(detail))
    assert other.status_code == 404

    empty = await _lecture(db_session, normal_user, deck_json=None)
    response = await client.patch(
        f"{LECTURES}/{empty.id}/deck",
        headers=user_headers,
        json=_payload(detail, content_version=1),
    )
    assert _detail_of(response) == (409, "not_ready")
    await db_session.refresh(lecture)
    assert lecture.content_version == 1


@pytest.mark.parametrize("kind", [RunKind.OUTLINE, RunKind.SLIDES])
async def test_save_is_locked_while_content_is_written(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    kind: RunKind,
):
    lecture = await _lecture(db_session, normal_user)
    detail = await _get(client, user_headers, lecture.id)
    await _active_run(db_session, lecture, kind)

    response = await _save(client, user_headers, detail, _payload(detail))

    assert _detail_of(response) == (409, "content_locked")


@pytest.mark.parametrize("kind", [RunKind.SLIDE_REWRITE, RunKind.IMAGE])
async def test_only_target_slides_are_locked(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    kind: RunKind,
):
    lecture = await _lecture(db_session, normal_user)
    detail = await _get(client, user_headers, lecture.id)
    await _active_run(db_session, lecture, kind, ["s2"])

    edited = _payload(detail)
    edited["slides"][1]["title"] = "Đổi"
    deleted = _payload(detail)
    del deleted["slides"][1]
    for payload in (edited, deleted):
        response = await _save(client, user_headers, detail, payload)
        assert _detail_of(response) == (409, "content_locked")
        assert response.json()["detail"]["slide_ids"] == ["s2"]

    # Slide khác sửa, xóa được; slide đích đổi chỗ được.
    free = _payload(detail)
    free["slides"][0]["title"] = "Đổi"
    free["slides"] = free["slides"][1::-1]
    saved = await _saved(client, user_headers, detail, free)
    assert [s["slide_id"] for s in saved["deck"]["slides"]] == ["s2", "s1"]


async def test_narration_run_locks_only_the_script(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)
    detail = await _get(client, user_headers, lecture.id)
    await _active_run(db_session, lecture, RunKind.NARRATION)

    payload = _payload(detail)
    payload["slides"][0]["narration_script"] = "Tự viết"
    response = await _save(client, user_headers, detail, payload)
    assert _detail_of(response) == (409, "content_locked")

    payload = _payload(detail)
    payload["slides"][0]["title"] = "Đổi"
    await _saved(client, user_headers, detail, payload)


async def test_video_run_does_not_lock(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)
    detail = await _get(client, user_headers, lecture.id)
    await _active_run(db_session, lecture, RunKind.VIDEO)

    payload = _payload(detail)
    payload["slides"][0] |= {"title": "Đổi", "narration_script": "Mới"}
    await _saved(client, user_headers, detail, payload)


# --- Lời đọc cũ ----------------------------------------------------------------------------------


def test_narration_hash_covers_what_the_script_talks_about():
    base = _slide(1, image_key="a.png")
    same = [
        _slide(9, image_key="a.png", title="Slide 1", bullets=["Ý 1"], speaker_notes="Khác"),
        _slide(1, image_key="b.png"),
    ]
    different = [
        _slide(1, bullets=["Khác"]),
        _slide(1, formula_latex="a^2"),
        _slide(1, code_block="print()"),
        _slide(1, callout="Lưu ý"),
        _slide(1, figure=FIGURE),
    ]
    for slide in same:
        assert narration_source_hash(slide) == narration_source_hash(base)
    for slide in different:
        assert narration_source_hash(slide) != narration_source_hash(base)
    for layout in ("visual_focus", "image_split"):
        first = _slide(1, layout=layout, image_key="a.png")
        second = _slide(1, layout=layout, image_key="b.png")
        assert narration_source_hash(first) != narration_source_hash(second)


async def test_stale_narration_is_reported_until_rewritten_or_confirmed(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)
    detail = await _get(client, user_headers, lecture.id)

    payload = _payload(detail)
    payload["slides"][0]["narration_script"] = "Lời giảng"
    saved = await _saved(client, user_headers, detail, payload)
    first = saved["deck"]["slides"][0]
    assert (first["narration_edited"], saved["stale_narration_slide_ids"]) == (True, [])

    payload = _payload(saved)
    payload["slides"][0]["bullets"] = ["Số liệu mới"]
    saved = await _saved(client, user_headers, saved, payload)
    assert saved["stale_narration_slide_ids"] == ["s1"]
    # Lưu tiếp mà không đụng lời đọc thì vẫn cũ.
    saved = await _saved(client, user_headers, saved, _payload(saved))
    assert saved["stale_narration_slide_ids"] == ["s1"]

    payload = _payload(saved)
    payload["slides"][0]["narration_confirmed"] = True
    saved = await _saved(client, user_headers, saved, payload)
    assert saved["stale_narration_slide_ids"] == []

    payload = _payload(saved)
    payload["slides"][0]["narration_script"] = ""
    saved = await _saved(client, user_headers, saved, payload)
    first = saved["deck"]["slides"][0]
    assert (first["narration_edited"], first["narration_source_hash"]) == (False, None)
    assert saved["stale_narration_slide_ids"] == []


# --- Khôi phục -----------------------------------------------------------------------------------


async def test_restore_deck_twice_returns_to_the_start(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    old_outline = [OUTLINE[0] | {"title": "Dàn ý cũ"}]
    lecture = await _lecture(
        db_session,
        normal_user,
        deck_previous_json=_deck(
            _slide(1, title="Bộ cũ"), outline_hash=slides_source_hash(old_outline)
        ),
    )
    detail = await _get(client, user_headers, lecture.id)
    payload = _payload(detail)
    payload["slides"][0]["title"] = "Đang sửa dở"
    await _saved(client, user_headers, detail, payload)
    await db_session.refresh(lecture)
    start = (lecture.deck_json, lecture.deck_previous_json, lecture.slides_source_hash)
    url = f"{LECTURES}/{lecture.id}/deck/restore"

    restored = (await client.post(url, headers=user_headers)).json()

    await db_session.refresh(lecture)
    assert restored["deck"]["slides"][0]["title"] == "Bộ cũ"
    assert (restored["slides_outdated"], restored["content_version"]) == (True, 3)
    assert lecture.slides_source_hash == slides_source_hash(old_outline)
    assert lecture.deck_previous_json == start[0]

    again = (await client.post(url, headers=user_headers)).json()

    await db_session.refresh(lecture)
    assert (lecture.deck_json, lecture.deck_previous_json, lecture.slides_source_hash) == start
    assert (again["slides_outdated"], again["content_version"]) == (False, 4)


@pytest.mark.parametrize(
    "kind", [RunKind.SLIDE_REWRITE, RunKind.IMAGE, RunKind.NARRATION, RunKind.SLIDES]
)
async def test_restore_deck_is_locked_while_ai_works(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    kind: RunKind,
):
    lecture = await _lecture(db_session, normal_user, deck_previous_json=_deck(title="Cũ"))
    await _active_run(db_session, lecture, kind, ["s1"])

    response = await client.post(f"{LECTURES}/{lecture.id}/deck/restore", headers=user_headers)

    assert _detail_of(response) == (409, "content_locked")


async def test_restore_without_previous_version(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user)
    base = f"{LECTURES}/{lecture.id}"

    for url in (f"{base}/deck/restore", f"{base}/slides/s1/restore"):
        response = await client.post(url, headers=user_headers)
        assert _detail_of(response) == (409, "not_ready")
    missing = await client.post(f"{base}/slides/nope/restore", headers=user_headers)
    assert missing.status_code == 404


async def test_restore_one_slide_swaps_with_its_previous_version(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    lecture = await _lecture(db_session, normal_user, _deck(_slide(1), _rich_slide(2)))
    start = lecture.deck_json
    url = f"{LECTURES}/{lecture.id}/slides/s2/restore"

    response = await client.post(url, headers=user_headers)

    assert response.status_code == 200, response.text
    await db_session.refresh(lecture)
    other, slide = lecture.deck_json["slides"]
    assert other == start["slides"][0]
    assert (slide["slide_id"], slide["slide_number"], slide["title"]) == ("s2", 2, "Bản cũ")
    assert slide["previous_slide"]["title"] == "Slide 2"
    assert "previous_slide" not in slide["previous_slide"]  # không lồng bản cũ
    assert (lecture.deck_previous_json, lecture.content_version) == (None, 2)

    await client.post(url, headers=user_headers)
    await db_session.refresh(lecture)
    again = lecture.deck_json["slides"][1]
    ignored = {"previous_slide": None}
    assert again | ignored == start["slides"][1] | ignored


@pytest.mark.parametrize("kind", [RunKind.SLIDE_REWRITE, RunKind.IMAGE, RunKind.NARRATION])
async def test_restore_slide_is_locked_while_ai_works_on_it(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    kind: RunKind,
):
    lecture = await _lecture(db_session, normal_user, _deck(_rich_slide(1)))
    await _active_run(db_session, lecture, kind, ["s1"])

    response = await client.post(f"{LECTURES}/{lecture.id}/slides/s1/restore", headers=user_headers)

    assert _detail_of(response) == (409, "content_locked")


# --- Soạn lại một slide --------------------------------------------------------------------------


async def test_rewrite_route_charges_one_and_targets_the_slide(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    events: Events,  # noqa: F811
):
    lecture = await _lecture(db_session, normal_user)
    base = f"{LECTURES}/{lecture.id}/slides"

    missing = await client.post(f"{base}/nope/rewrite", headers=user_headers)
    assert missing.status_code == 404
    response = await client.post(f"{base}/s2/rewrite", headers=user_headers)

    assert response.status_code == 202, response.text
    job = response.json()["job"]
    assert (job["kind"], job["credit_cost"], job["target_slide_ids"]) == (
        "slide_rewrite",
        1,
        ["s2"],
    )
    assert events.jobs == ["run_slide_rewrite"]


@pytest.fixture
def rewrite(monkeypatch: pytest.MonkeyPatch, sessions: Sessions) -> Sessions:  # noqa: F811
    monkeypatch.setattr(worker, "AsyncSessionLocal", sessions)
    return sessions


async def _rewrite_job(sessions: Sessions, user: User) -> tuple[Lecture, LectureJob]:  # noqa: F811
    deck = _deck(_slide(1), _rich_slide(2, teacher_edited=True, teacher_reviewed=True), _slide(3))
    lecture = await _committed_lecture(
        sessions,
        user,
        deck_json=deck,
        deck_previous_json=_deck(title="Bộ trước"),
        status=LectureStatus.SLIDES_READY,
    )
    async with sessions() as db:
        job = await deck_editing.request_rewrite(db, lecture, "s2")
    return lecture, job


async def test_rewrite_replaces_one_slide_and_keeps_edits_saved_meanwhile(
    rewrite: Sessions,
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
):
    lecture, job = await _rewrite_job(rewrite, committed_user)
    start = lecture.deck_json
    draft = LectureComposer._draft_chapter_slides

    async def save_while_drafting(self: LectureComposer, **kwargs: Any):
        slides = [
            {k: s[k] for k in CLIENT_FIELDS} for s in (await _reload(rewrite, lecture))[0].deck_json["slides"]
        ]
        slides[0]["title"] = "Sửa trong lúc AI soạn"
        async with rewrite() as db:
            body = SaveDeckRequest(content_version=1, deck_title="Bộ slide", slides=slides[::-1])
            await deck_editing.save_deck(db, lecture.id, body)
        return await draft(self, **kwargs)

    monkeypatch.setattr(LectureComposer, "_draft_chapter_slides", save_while_drafting)

    assert await worker.run_slide_rewrite({}, str(job.id)) == "completed"

    saved = (await _reload(rewrite, lecture))[0]
    third, new, first = saved.deck_json["slides"]
    old = start["slides"][1]
    assert first["title"] == "Sửa trong lúc AI soạn"
    assert third == start["slides"][2] | {"slide_number": 1}
    assert new["bullets"] != old["bullets"]
    assert (new["slide_id"], new["slide_number"]) == ("s2", 2)
    for name in worker.KEPT_FIELDS:
        assert new[name] == old[name], name
    assert new["previous_slide"] == {k: v for k, v in old.items() if k != "previous_slide"}
    assert (new["teacher_edited"], new["teacher_reviewed"]) == (False, False)
    assert (new["grounding_status"], new["grounding_issues"]) == ("grounded", [])
    assert new["source_section_ids"] == ["sec_01"]
    assert saved.deck_previous_json["deck_title"] == "Bộ trước"
    assert saved.content_version == 3
    assert narration_source_hash(SlideSpec.model_validate(new)) != new["narration_source_hash"]
    async with rewrite() as db:
        done = await db.get_one(LectureJob, job.id)
        assert done.status == LectureJobStatus.COMPLETED
        assert done.agent_trace
        assert (await db.get_one(User, committed_user.id)).credit_balance == 29


async def test_rewrite_sends_current_slide_neighbours_and_source_to_the_model(
    rewrite: Sessions,
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
):
    lecture, job = await _rewrite_job(rewrite, committed_user)
    prompts: list[str] = []
    replies = [{"slides": [{"title": "Mới", "bullets": ["Ai biết vì sao lá xanh?"]}] * 2}]

    async def create(self: AsyncCompletions, **kwargs: Any):
        prompts.append(kwargs["messages"][-1]["content"])
        content = json.dumps(replies.pop(0))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
    monkeypatch.setattr(settings, "ENABLE_GROUNDING_VERIFIER", False)
    monkeypatch.setattr(AsyncCompletions, "create", create)

    assert await worker.run_slide_rewrite({}, str(job.id)) == "completed"

    for text in ("Slide 1", "Slide 3", "Slide 2", "Ý 2", "Nội dung trang 1.", "đúng 1"):
        assert text in prompts[0], text
    assert "Nội dung trang 2." not in prompts[0]
    slides = (await _reload(rewrite, lecture))[0].deck_json["slides"]
    assert [s["title"] for s in slides] == ["Slide 1", "Mới", "Slide 3"]
    # Chưa đối chiếu được, và câu hỏi do AI tự đặt.
    assert slides[1]["grounding_status"] == "needs_review"
    assert slides[1]["grounding_issues"][0] == UNCHECKED_ISSUE
    assert len(slides[1]["grounding_issues"]) == 2


async def test_failed_rewrite_refunds_and_keeps_the_deck(
    rewrite: Sessions,
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
):
    lecture, job = await _rewrite_job(rewrite, committed_user)

    async def fail(self: LectureComposer, **kwargs: Any):
        raise ValueError("LLM down")

    monkeypatch.setattr(LectureComposer, "_draft_chapter_slides", fail)

    with pytest.raises(ValueError):
        await worker.run_slide_rewrite({}, str(job.id))

    saved = (await _reload(rewrite, lecture))[0]
    assert (saved.deck_json, saved.content_version) == (lecture.deck_json, 1)
    async with rewrite() as db:
        assert (await db.get_one(User, committed_user.id)).credit_balance == 30


async def test_cancelled_rewrite_never_calls_the_model(
    rewrite: Sessions,
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
):
    lecture, job = await _rewrite_job(rewrite, committed_user)
    update = worker.update_progress

    async def cancel_first(db: AsyncSession, *args: Any) -> None:
        async with rewrite() as other:
            await runs.cancel_run(other, lecture_id=lecture.id, job_id=job.id)
        await update(db, *args)

    async def must_not_run(self: LectureComposer, **kwargs: Any):
        raise AssertionError("LLM called")

    monkeypatch.setattr(worker, "update_progress", cancel_first)
    monkeypatch.setattr(LectureComposer, "_draft_chapter_slides", must_not_run)

    assert await worker.run_slide_rewrite({}, str(job.id)) == "stopped"
    assert (await _reload(rewrite, lecture))[0].deck_json == lecture.deck_json


# --- Trang HTML ----------------------------------------------------------------------------------


def test_html_shows_user_text_as_text():
    script = "<script>alert(1)</script>"
    deck = SlideDeckSpec(
        deck_title=script,
        slides=[
            _slide(
                1,
                title="vector<int>",
                bullets=[script],
                code_block="a<b && c>d",
                speaker_notes='"><img src=x>',
            )
        ],
    )

    html = SlideRenderer().render_html_deck(deck).decode()

    assert "vector&lt;int&gt;" in html
    assert "vector<int>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert script not in html
    assert "<img src=x>" not in html
    assert "a&lt;b &amp;&amp; c&gt;d" in html
    assert "&amp;lt;" not in html  # không escape hai lần
    assert "font-family: Inter, 'DejaVu Sans'" in html
