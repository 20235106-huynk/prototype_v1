"""Lần chạy soạn slide từ dàn ý đã duyệt và Tạo nhanh (PR-FLOW-04)."""

import json
import uuid
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.lectures import runs
from app.domains.lectures.composer import (
    REVIEW_FAILED_ISSUE,
    UNCHECKED_ISSUE,
    ChapterSlidesDraft,
    CriticReview,
    LectureComposer,
    SlideDraft,
)
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.schemas import OutlineSection
from app.domains.lectures.source import slides_source_hash
from app.domains.lectures.standards_check import AI_QUESTION_ISSUE
from app.media.image_gen import ImageGenService
from app.media.slide_spec import SlideDeckSpec
from app.workers.runs import slides as slides_worker
from tests.test_outline_flow import (  # noqa: F401 (events, sessions là fixture)
    DECK,
    LECTURES,
    Events,
    Sessions,
    _committed_lecture,
    _material,
    _reload,
    events,
    sessions,
)


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch, sessions: Sessions) -> Sessions:  # noqa: F811
    monkeypatch.setattr(slides_worker, "AsyncSessionLocal", sessions)
    return sessions


def _section(**fields: Any) -> dict:
    data = {"title": "Phần", "minutes": 10, "slide_count": 2, "source_section_ids": ["sec_01"]}
    return OutlineSection(**data | fields).model_dump()


OUTLINE = [
    _section(title="Mở đầu", activity="opening", slide_count=1),
    _section(title="Kiến thức", activity="knowledge", slide_count=4),
    _section(title="Luyện tập", activity="practice", slide_count=2),
    _section(title="Vận dụng", activity="application", slide_count=3),
]


async def _run(sessions: Sessions, lecture: Lecture, *, quick: bool = False) -> str:  # noqa: F811
    async with sessions() as db:
        job = await runs.start_run(
            db,
            lecture_id=lecture.id,
            kind=RunKind.SLIDES,
            cost=10,
            run_input={"propose_outline": True} if quick else None,
        )
    return await slides_worker.run_slides({}, str(job.id))


def _deck(lecture: Lecture) -> SlideDeckSpec:
    return SlideDeckSpec.model_validate(lecture.deck_json)


def _draft(count: int = 2, **fields: Any) -> ChapterSlidesDraft:
    return ChapterSlidesDraft(slides=[SlideDraft(**{"title": "T"} | fields)] * count)


def _review(score: float = 9.0, **fields: Any) -> CriticReview:
    return CriticReview(**{"approved": True, "score": score} | fields)


def _fake_composer(
    monkeypatch: pytest.MonkeyPatch, drafts: list, reviews: list
) -> list[str]:
    """Trả lần lượt từng bản nháp và kết quả đối chiếu. Trả danh sách góp ý mỗi lượt soạn."""
    feedback: list[str] = []

    async def draft(self: LectureComposer, **kwargs: Any) -> ChapterSlidesDraft:
        feedback.append(kwargs["revision_feedback"])
        item = drafts.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def review(self: LectureComposer, **kwargs: Any) -> CriticReview | None:
        return reviews.pop(0)

    monkeypatch.setattr(LectureComposer, "_draft_chapter_slides", draft)
    monkeypatch.setattr(LectureComposer, "_review_chapter", review)
    return feedback


async def _write(
    db: AsyncSession, user: User, *sections: dict, **fields: Any
) -> SlideDeckSpec:
    material = await _material(db, user)
    lecture = Lecture(
        user_id=user.id,
        material_id=material.id,
        **{"title": "Quang hợp", "subject_pack": "general", "language": "vi", "objectives": []} | fields,
    )

    async def ignore(event: str, data: dict) -> None:
        pass

    deck, _ = await LectureComposer().write_slides(
        db=db,
        lecture=lecture,
        outline=[OutlineSection.model_validate(s) for s in sections or [_section()]],
        on_event=ignore,
    )
    return deck


async def test_deck_takes_the_background_motif_of_the_pack(
    db_session: AsyncSession, normal_user: User
):
    deck = await _write(db_session, normal_user, subject_pack="languages")
    assert deck.background_motif == "clean_cards"


# --- Route ---------------------------------------------------------------------------------------


async def test_slides_needs_outline_and_charges_ten(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    events: Events,  # noqa: F811
):
    material = await _material(db_session, normal_user)
    lecture = Lecture(user_id=normal_user.id, material_id=material.id, title="A")
    db_session.add(lecture)
    await db_session.commit()

    missing = await client.post(f"{LECTURES}/{lecture.id}/slides", headers=user_headers)
    assert (missing.status_code, missing.json()["detail"]["code"]) == (409, "not_ready")

    lecture.outline_json = OUTLINE
    await db_session.commit()
    response = await client.post(f"{LECTURES}/{lecture.id}/slides", headers=user_headers)

    assert response.status_code == 202, response.text
    job = response.json()["job"]
    assert (job["kind"], job["credit_cost"]) == ("slides", 10)
    assert events.jobs == ["run_slides"]


@pytest.mark.parametrize("has_outline", [False, True])
async def test_quick_create_charges_up_front(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict,
    events: Events,  # noqa: F811
    has_outline: bool,
):
    material = await _material(db_session, normal_user)
    lecture = Lecture(user_id=normal_user.id, material_id=material.id, title="A")
    if has_outline:
        lecture.outline_json = OUTLINE
        lecture.status = LectureStatus.SLIDES_READY
        lecture.deck_json = DECK
    db_session.add(lecture)
    await db_session.commit()

    response = await client.post(f"{LECTURES}/{lecture.id}/quick-create", headers=user_headers)

    assert response.status_code == 202, response.text
    job = await db_session.get_one(LectureJob, uuid.UUID(response.json()["job"]["id"]))
    assert (job.kind, job.credit_cost, job.run_input) == (
        RunKind.SLIDES,
        10,
        {"propose_outline": True},
    )


# --- Lần chạy ------------------------------------------------------------------------------------


async def test_run_follows_outline_and_keeps_previous_deck(
    worker: Sessions,
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
):
    async def no_images(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("Lần chạy slides không được vẽ hình AI")

    for name in dir(ImageGenService):
        if not name.startswith("__"):
            monkeypatch.setattr(ImageGenService, name, no_images)
    lecture = await _committed_lecture(
        worker, committed_user, outline_json=OUTLINE, include_images=True, deck_json=DECK
    )

    assert await _run(worker, lecture) == "completed"

    saved, job, balance = await _reload(worker, lecture)
    deck = _deck(saved)
    assert [s.title.split(" (")[0] for s in deck.slides] == (
        ["Mở đầu"] + ["Kiến thức"] * 4 + ["Luyện tập"] * 2 + ["Vận dụng"] * 3
    )
    assert [s.slide_number for s in deck.slides] == list(range(1, 11))
    assert (deck.slides[0].layout, deck.slides[-1].layout) == ("title", "summary")
    assert len({s.layout for s in deck.slides}) > 2
    assert len({s.slide_id for s in deck.slides}) == 10
    for slide in deck.slides:
        assert (slide.narration_script, slide.image_key) == ("", None)
        assert (slide.grounding_status, slide.grounding_issues) == ("grounded", [])
        assert slide.source_section_ids == ["sec_01"]
        assert slide.source_citations == ["sec_01: Trang 1"]
    assert any("Nội dung trang 1." in b for s in deck.slides for b in s.bullets)
    assert any(s.image_prompt and s.image_hint for s in deck.slides)
    assert saved.deck_previous_json == DECK
    assert saved.status == LectureStatus.SLIDES_READY
    assert saved.slides_source_hash == deck.outline_hash == slides_source_hash(OUTLINE)
    assert (saved.outline_json, saved.content_version) == (OUTLINE, 2)
    assert (job.status, balance) == (LectureJobStatus.COMPLETED, 20)
    assert job.agent_trace
    progress = [data["progress"] for name, data in events.sent if name == "progress"]
    assert progress == sorted(progress) and len(set(progress)) >= 6

    # Soạn lại lần hai: bộ vừa soạn thành bộ trước.
    first = saved.deck_json
    assert await _run(worker, lecture) == "completed"
    saved = await _lecture(worker, lecture)
    assert saved.deck_previous_json == first
    assert saved.deck_json != first


async def _lecture(sessions: Sessions, lecture: Lecture) -> Lecture:  # noqa: F811
    async with sessions() as db:
        return await db.get_one(Lecture, lecture.id)


async def test_quick_create_saves_outline_with_deck(
    worker: Sessions, committed_user: User, events: Events  # noqa: F811
):
    lecture = await _committed_lecture(worker, committed_user)

    assert await _run(worker, lecture, quick=True) == "completed"

    saved, job, balance = await _reload(worker, lecture)
    deck = _deck(saved)
    assert {s["slide_count"] for s in saved.outline_json} == {None}
    assert len(deck.slides) > len(saved.outline_json)
    assert saved.slides_source_hash == slides_source_hash(saved.outline_json)
    assert saved.outline_source_hash and saved.status == LectureStatus.SLIDES_READY
    assert (saved.deck_previous_json, balance) == (None, 20)
    assert {e["agent"] for e in job.agent_trace} >= {"CurriculumArchitect", "SubjectTeacher"}


@pytest.mark.parametrize(("quick", "stage"), [(False, "slides"), (True, "slides"), (True, "outline")])
async def test_failure_refunds_and_keeps_old_content(
    worker: Sessions,
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    quick: bool,
    stage: str,
):

    async def boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("LLM lỗi")

    method = "propose_outline" if stage == "outline" else "_draft_chapter_slides"
    monkeypatch.setattr(LectureComposer, method, boom)
    lecture = await _committed_lecture(
        worker, committed_user, outline_json=OUTLINE, deck_json=DECK
    )

    with pytest.raises(RuntimeError):
        await _run(worker, lecture, quick=quick)

    saved, job, balance = await _reload(worker, lecture)
    assert (saved.outline_json, saved.deck_json, saved.deck_previous_json) == (OUTLINE, DECK, None)
    assert (job.status, balance) == (LectureJobStatus.FAILED, 30)


@pytest.mark.parametrize("status", [LectureJobStatus.CANCELLED, LectureJobStatus.FAILED])
async def test_stopped_run_writes_nothing(
    worker: Sessions,
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    status: LectureJobStatus,
):
    lecture = await _committed_lecture(
        worker, committed_user, outline_json=OUTLINE, deck_json=DECK
    )
    original = LectureComposer._draft_chapter_slides

    async def stop(self: LectureComposer, **kwargs: Any) -> ChapterSlidesDraft:
        async with worker() as db:
            _, job, _ = await _reload(worker, lecture)
            (await db.get_one(LectureJob, job.id)).status = status
            await db.commit()
        return await original(self, **kwargs)

    monkeypatch.setattr(LectureComposer, "_draft_chapter_slides", stop)

    assert await _run(worker, lecture, quick=True) == "stopped"

    saved, job, _ = await _reload(worker, lecture)
    assert (saved.outline_json, saved.deck_json, saved.deck_previous_json) == (OUTLINE, DECK, None)
    assert (saved.content_version, job.status) == (1, status)


# --- Composer ------------------------------------------------------------------------------------


@pytest.fixture
def live(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "AGENT_MAX_REVISION_LOOPS", 2)
    monkeypatch.setattr(settings, "AGENT_DECK_POLISH_LOOPS", 0)


async def test_best_draft_wins_and_high_score_without_grounding_fails(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch, live: None
):
    feedback = _fake_composer(
        monkeypatch,
        [_draft(title="Tốt hơn"), _draft(1, title="Kém hơn", replaces=1)],
        [
            _review(8, approved=False, issues=["Số liệu bịa"]),
            _review(9.9, grounding_ok=False),
        ],
    )

    deck = await _write(db_session, normal_user)

    assert len(feedback) == 2 and "Số liệu bịa" in feedback[1]
    assert [s.title for s in deck.slides] == ["Tốt hơn"] * 2
    assert {s.grounding_status for s in deck.slides} == {"needs_review"}
    assert deck.slides[0].grounding_issues == ["Số liệu bịa"]


async def test_passing_retry_is_kept_over_higher_score(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch, live: None
):
    _fake_composer(
        monkeypatch,
        [_draft(title="Bịa"), _draft(1, title="Đúng", replaces=2)],
        [_review(9.9, grounding_ok=False), _review(8.5)],
    )

    deck = await _write(db_session, normal_user)

    # Chỉ slide bị nêu tên được thay.
    assert [(s.title, s.grounding_status) for s in deck.slides] == [
        ("Bịa", "grounded"),
        ("Đúng", "grounded"),
    ]


async def test_review_error_marks_needs_review_without_redraft(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch, live: None
):
    calls: list[int] = []

    async def create(**kwargs: Any) -> Any:
        calls.append(1)
        schema = kwargs["messages"][0]["content"]
        content = "không phải JSON"
        if "ChapterSlidesDraft" in schema:
            slide = {"title": "A", "image_key": "x/y.png", "slide_id": "hack", "image_url": "u"}
            slide |= {"grounding_status": "grounded", "narration_script": "đọc"}
            slide |= {"source_section_ids": ["[sec_99]"], "image_prompt": "p", "image_hint": "h"}
            content = json.dumps({"slides": [slide, slide]})
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    original = LectureComposer.__init__

    def init(self: LectureComposer) -> None:
        original(self)
        self._client = client

    monkeypatch.setattr(LectureComposer, "__init__", init)
    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)

    deck = await _write(db_session, normal_user, include_images=False)

    assert len(calls) == 3  # một lượt soạn, một lượt đối chiếu và một lượt xin sửa JSON
    first = deck.slides[0]
    assert (first.grounding_status, first.grounding_issues) == (
        "needs_review",
        [REVIEW_FAILED_ISSUE],
    )
    # Trường do máy chủ quản lý bị bỏ.
    assert first.slide_id != "hack" and first.slide_id != deck.slides[1].slide_id
    assert (first.image_key, first.image_url, first.narration_script) == (None, None, "")
    assert (first.image_prompt, first.image_hint) == (None, None)
    assert first.source_section_ids == ["sec_01"]


async def test_teacher_slide_count_is_followed(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch, live: None
):
    monkeypatch.setattr(settings, "AGENT_CHAPTER_BATCH_SIZE", 1)  # bản nháp giả trả theo thứ tự
    _fake_composer(
        monkeypatch,
        [_draft(25), _draft(1), _draft(2), _draft(1), _draft(1), _draft(0), _draft(0)],
        [_review() for _ in range(3)],
    )

    deck = await _write(
        db_session,
        normal_user,
        _section(slide_count=20),  # thừa: cắt
        _section(slide_count=3),  # viết tiếp tới khi đủ
        _section(slide_count=3),  # hết ý khi mới có 2 slide
    )

    assert len(deck.slides) == 25
    assert {s.grounding_status for s in deck.slides[:23]} == {"grounded"}
    assert "2/3" in deck.slides[-1].grounding_issues[0]


async def test_open_sections_stay_under_the_safety_limit(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "MAX_DECK_SLIDES", 5)

    deck = await _write(
        db_session, normal_user, *[_section(slide_count=None, minutes=60)] * 2
    )

    assert len(deck.slides) == 5


@pytest.mark.parametrize("no_source", [False, True])
async def test_unchecked_slides_need_review(
    db_session: AsyncSession,
    normal_user: User,
    monkeypatch: pytest.MonkeyPatch,
    no_source: bool,
):
    monkeypatch.setattr(settings, "ENABLE_GROUNDING_VERIFIER", no_source)
    fields = {"material_id": None} if no_source else {}
    lecture = Lecture(user_id=normal_user.id, title="A", objectives=[], **fields)
    if not no_source:
        lecture.material_id = (await _material(db_session, normal_user)).id

    async def ignore(event: str, data: dict) -> None:
        pass

    deck, _ = await LectureComposer().write_slides(
        db=db_session,
        lecture=lecture,
        outline=[OutlineSection.model_validate(_section())],
        on_event=ignore,
    )

    assert deck.slides[0].grounding_issues == [UNCHECKED_ISSUE]
    assert deck.slides[0].grounding_status == "needs_review"


async def test_source_stays_in_page_range_and_ai_questions_are_marked(
    db_session: AsyncSession, normal_user: User, monkeypatch: pytest.MonkeyPatch, live: None
):
    _fake_composer(
        monkeypatch,
        [_draft(title="Vì sao lá xanh?", source_section_ids=["sec_01", "sec_03"])],
        [_review()],
    )

    deck = await _write(
        db_session,
        normal_user,
        _section(source_section_ids=["sec_01"]),  # nằm ngoài khoảng trang của bài
        source_page_start=2,
        source_page_end=2,
    )

    slide = deck.slides[0]
    assert slide.source_section_ids == ["sec_02"]
    assert slide.grounding_issues == [AI_QUESTION_ISSUE]


# --- slide_id của bài cũ -------------------------------------------------------------------------


async def test_old_slides_get_stable_ids(
    client: httpx.AsyncClient, db_session: AsyncSession, normal_user: User, user_headers: dict
):
    old = {"deck_title": "Cũ", "slides": [{"slide_number": 1, "title": "A"}] * 2}
    lecture = Lecture(user_id=normal_user.id, title="A", deck_json=old)
    db_session.add(lecture)
    await db_session.commit()

    async def read() -> list[str]:
        db_session.expunge_all()
        body = (await client.get(f"{LECTURES}/{lecture.id}", headers=user_headers)).json()
        return [s["slide_id"] for s in body["deck"]["slides"]]

    first = await read()

    assert len(set(first)) == 2
    assert await read() == first
    db_session.expunge_all()
    row = await db_session.get_one(Lecture, lecture.id)
    assert [s["slide_id"] for s in row.deck_json["slides"]] == first
