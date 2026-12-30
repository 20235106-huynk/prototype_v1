"""Loại tiết, chia thời gian, sức học và tùy chọn của gói môn lưu theo từng bài."""

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture
from app.domains.lectures.source import outline_source_hash
from app.ports import SubjectModule
from app.ports.registry import use_modules
from tests.test_ports import manifest

LECTURES = "/api/v1/lectures"
LESSON_TYPES = [
    {
        "id": "new_lesson",
        "label": "Bài mới",
        "activities": [
            {"id": "warm_up", "label": "Khởi động", "role": "opening", "time_share": 0.2},
            {"id": "learn", "label": "Hình thành", "role": "knowledge", "time_share": 0.8},
        ],
    },
    {
        "id": "review",
        "label": "Ôn tập",
        "activities": [
            {"id": "recall", "label": "Nhắc lại", "role": "knowledge", "time_share": 0.5},
            {"id": "solve", "label": "Giải bài", "role": "practice", "time_share": 0.5},
        ],
    },
]
OPTIONS = [
    {"id": "graph", "label": "Vẽ đồ thị", "kind": "toggle", "default": True},
    {
        "id": "exercises",
        "label": "Số bài tập",
        "kind": "number",
        "minimum": 1,
        "maximum": 20,
        "lesson_types": ["review"],
    },
]
# Gói thử dùng mã "general" vì bài giảng chỉ nhận môn đang có.
PACK = SubjectModule(manifest("general", lesson_types=LESSON_TYPES, options=OPTIONS, version=3))


@pytest.fixture(autouse=True)
def plugged():
    with use_modules(PACK):
        yield


async def _create(client: httpx.AsyncClient, headers: dict, **fields) -> httpx.Response:
    return await client.post(LECTURES, headers=headers, json={"title": "Bài thử", **fields})


async def _patch(client: httpx.AsyncClient, headers: dict, lecture: dict, **fields):
    body = {"content_version": lecture["content_version"], **fields}
    return await client.patch(f"{LECTURES}/{lecture['id']}", headers=headers, json=body)


async def test_choices_are_saved_and_returned(client: httpx.AsyncClient, user_headers: dict):
    created = await _create(
        client,
        user_headers,
        lesson_type_id="review",
        activity_minutes={"recall": 15, "solve": 30},
        ability_level="advanced",
        pack_options={"graph": False, "exercises": 5},
    )
    assert created.status_code == 201, created.text
    lecture = created.json()
    assert lecture["lesson_type_id"] == "review"
    assert lecture["activity_minutes"] == {"recall": 15, "solve": 30}
    assert lecture["ability_level"] == "advanced"
    assert lecture["pack_options"] == {"graph": False, "exercises": 5}

    changed = await _patch(client, user_headers, lecture, pack_options={"graph": True})
    assert changed.status_code == 200, changed.text
    assert changed.json()["pack_options"] == {"graph": True}
    assert changed.json()["lesson_type_id"] == "review"


async def test_old_requests_still_work(client: httpx.AsyncClient, user_headers: dict):
    lecture = (await _create(client, user_headers)).json()
    assert lecture["lesson_type_id"] == ""
    assert lecture["activity_minutes"] == {} and lecture["pack_options"] == {}
    assert lecture["ability_level"] == "standard"


@pytest.mark.parametrize(
    "fields",
    [
        {"lesson_type_id": "khong_co"},
        {"pack_options": {"khong_co": True}},
        {"pack_options": {"graph": "có"}},
        {"lesson_type_id": "review", "pack_options": {"exercises": 21}},
        {"lesson_type_id": "new_lesson", "pack_options": {"exercises": 5}},
        {"lesson_type_id": "review", "activity_minutes": {"warm_up": 45}},
        {"lesson_type_id": "review", "activity_minutes": {"recall": 10, "solve": 10}},
        {"lesson_type_id": "review", "activity_minutes": {"recall": -5, "solve": 50}},
        {"activity_minutes": {"recall": 45}},
        {"ability_level": "khac"},
    ],
)
async def test_wrong_choices_are_rejected(
    client: httpx.AsyncClient, user_headers: dict, fields: dict
):
    assert (await _create(client, user_headers, **fields)).status_code == 422
    lecture = (await _create(client, user_headers)).json()
    assert (await _patch(client, user_headers, lecture, **fields)).status_code == 422


async def test_changing_the_lesson_type_drops_what_no_longer_fits(
    client: httpx.AsyncClient, user_headers: dict
):
    lecture = (
        await _create(
            client,
            user_headers,
            lesson_type_id="review",
            activity_minutes={"recall": 15, "solve": 30},
            pack_options={"graph": False, "exercises": 5},
        )
    ).json()
    changed = (await _patch(client, user_headers, lecture, lesson_type_id="new_lesson")).json()
    assert changed["activity_minutes"] == {}
    assert changed["pack_options"] == {"graph": False}


async def test_changing_the_subject_clears_the_choices_of_the_old_one(
    client: httpx.AsyncClient, user_headers: dict
):
    lecture = (
        await _create(
            client,
            user_headers,
            lesson_type_id="review",
            ability_level="support",
            pack_options={"graph": False},
        )
    ).json()
    changed = await _patch(client, user_headers, lecture, subject_pack="stem_math_physics")
    assert changed.status_code == 200, changed.text
    assert changed.json()["lesson_type_id"] == "" and changed.json()["pack_options"] == {}
    assert changed.json()["ability_level"] == "support"


async def test_changing_the_duration_keeps_the_split(client: httpx.AsyncClient, user_headers: dict):
    lecture = (
        await _create(
            client,
            user_headers,
            lesson_type_id="review",
            activity_minutes={"recall": 15, "solve": 30},
        )
    ).json()
    changed = (await _patch(client, user_headers, lecture, duration_minutes=90)).json()
    assert changed["activity_minutes"] == {"recall": 30, "solve": 60}


async def test_lecture_of_a_removed_pack_can_still_be_edited(
    client: httpx.AsyncClient, user_headers: dict
):
    lecture = (
        await _create(
            client, user_headers, lesson_type_id="review", pack_options={"exercises": 5}
        )
    ).json()
    with use_modules():
        changed = await _patch(client, user_headers, lecture, title="Tên mới")
    assert changed.status_code == 200, changed.text
    assert changed.json()["pack_options"] == {"exercises": 5}


async def test_pack_list_describes_types_and_options(client: httpx.AsyncClient):
    packs = {p["id"]: p for p in (await client.get("/api/v1/packs")).json()}
    general = packs["general"]
    assert [t["id"] for t in general["lesson_types"]] == ["new_lesson", "review"]
    assert general["lesson_types"][1]["activities"][1]["label"] == "Giải bài"
    assert [o["id"] for o in general["options"]] == ["graph", "exercises"]
    assert packs["stem_math_physics"]["lesson_types"] == [] and packs["stem_math_physics"]["options"] == []


def _lecture(user: User, **fields) -> Lecture:
    defaults = {
        "user_id": user.id,
        "title": "Bài thử",
        "grade_level": "",
        "duration_minutes": 40,
        "teaching_goals": "",
        "objectives": [],
        "subject_pack": "general",
        "language": "vi",
        "jobs": [],
    }
    return Lecture(**defaults | fields)


def test_choices_change_the_outline_hash_but_old_lectures_keep_theirs(normal_user: User):
    old = outline_source_hash(_lecture(normal_user))
    blank = _lecture(
        normal_user,
        lesson_type_id="",
        activity_minutes={},
        ability_level="standard",
        pack_options={},
    )
    assert outline_source_hash(blank) == old
    for change in (
        {"lesson_type_id": "review"},
        {"ability_level": "advanced"},
        {"pack_options": {"graph": False}},
        {"lesson_type_id": "review", "activity_minutes": {"recall": 10, "solve": 30}},
    ):
        assert outline_source_hash(_lecture(normal_user, **change)) != old
    # Nâng phiên bản gói không làm bài cũ thành lỗi thời.
    assert outline_source_hash(_lecture(normal_user, pack_version=9)) == old


async def test_outline_follows_the_chosen_lesson_type(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    seen: list[list[tuple[str, str, float]]] = []
    original = LectureComposer._plan_curriculum

    async def spy(self, **kwargs):
        seen.append([(a.activity, a.label, a.time_share) for a in kwargs["structure"]])
        return await original(self, **kwargs)

    monkeypatch.setattr(LectureComposer, "_plan_curriculum", spy)

    async def ignore(_event: str, _data: dict) -> None:
        return None

    for minutes in ({}, {"recall": 10, "solve": 30}):
        lecture = _lecture(normal_user, lesson_type_id="review", activity_minutes=minutes)
        db_session.add(lecture)
        await db_session.commit()
        await LectureComposer().propose_outline(db=db_session, lecture=lecture, on_event=ignore)

    assert seen == [
        [("knowledge", "Nhắc lại", 0.5), ("practice", "Giải bài", 0.5)],
        [("knowledge", "Nhắc lại", 0.25), ("practice", "Giải bài", 0.75)],
    ]
