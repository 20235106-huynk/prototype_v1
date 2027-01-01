"""AI chọn hình khoa học khi soạn slide và API sửa thông số (PR-PIPE-14)."""

import asyncio
import json
import os
import shutil
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from openai.resources.chat.completions import AsyncCompletions
from pydantic import TypeAdapter
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.storage import get_private_storage
from app.domains.auth.models import User
from app.domains.lectures import runs, slide_images
from app.domains.lectures.composer import (
    REPAIRED_FIGURE_ISSUE,
    ChapterSlidesDraft,
    CriticReview,
    LectureComposer,
    SlideDraft,
)
from app.domains.lectures.figure_slides import FIGURE_GUIDE, parse_figure
from app.domains.lectures.models import (
    CustomSubjectPack,
    Lecture,
    LectureJob,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS
from app.domains.lectures.schemas import OutlineSection
from app.domains.materials.models import MaterialImage
from app.media.figures import Figure, FigureError, FigureKind, figure_file_name
from app.media.slide_spec import SlideSpec
from app.workers.runs import slides as slides_worker
from tests.sample_files import make_image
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
from tests.test_slides_run import _run, _section, worker  # noqa: F401

STEM = "stem_math_physics"
PNG = b"\x89PNG fake"
GRAPH = {"kind": "function_graph", "expression": "x^2"}
INCLINE = {"kind": "force_diagram", "scene": "inclined_plane", "angle_degrees": 30, "mass_kg": 4}
BAD = {"kind": "function_graph", "expression": "x^2", "x_min": 3, "x_max": 1}
FIGURE = TypeAdapter(Figure)


@pytest.fixture
def renders(monkeypatch: pytest.MonkeyPatch) -> list[Figure]:
    """Thay Tectonic: ghi lại hình được yêu cầu vẽ."""
    calls: list[Figure] = []

    async def render(figure: Figure) -> bytes:
        calls.append(figure)
        return PNG

    monkeypatch.setattr(slide_images, "render_figure", render)
    return calls


class Model:
    """Thay LLM: trả lần lượt từng câu trả lời, ghi lại (system, user) của mỗi lượt gọi."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *replies: Any) -> None:
        self.replies, self.calls = list(replies), []

        async def create(_: AsyncCompletions, **kwargs: Any):
            self.calls.append(tuple(m["content"] for m in kwargs["messages"]))
            reply = self.replies.pop(0)
            if isinstance(reply, BaseException):
                raise reply
            message = SimpleNamespace(content=json.dumps(reply))
            return SimpleNamespace(
                choices=[SimpleNamespace(message=message, finish_reason="stop")]
            )

        monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
        monkeypatch.setattr(settings, "AGENT_MAX_REVISION_LOOPS", 1)
        monkeypatch.setattr(settings, "AGENT_DECK_POLISH_LOOPS", 0)
        monkeypatch.setattr(AsyncCompletions, "create", create)


def _slides_reply(*slides: dict) -> dict:
    return {"slides": [{"title": f"Slide {i}"} | s for i, s in enumerate(slides, start=1)]}


APPROVED = {"approved": True, "score": 9.0}


async def _write(
    db: AsyncSession, user: User, *, count: int = 1, material: Any = None, **fields: Any
) -> tuple[list[SlideSpec], list[dict]]:
    material = material or await _material(db, user)
    fields = {"subject_pack": STEM, "include_images": True} | fields
    lecture = Lecture(
        user_id=user.id,
        material_id=material.id,
        title="Hàm số",
        language="vi",
        objectives=[],
        **fields,
    )

    async def ignore(event: str, data: dict) -> None:
        pass

    deck, trace = await LectureComposer().write_slides(
        db=db,
        lecture=lecture,
        outline=[OutlineSection.model_validate(_section(slide_count=count))],
        on_event=ignore,
    )
    return deck.slides, trace


async def _custom_pack(db: AsyncSession, user: User, *kinds: str) -> str:
    pack = CustomSubjectPack(
        user_id=user.id,
        slug=f"custom-{user.id.hex[:12]}",
        name="Gói riêng",
        pedagogical_framework="Bloom",
        slide_blueprint_rules="",
        teacher_style_guidelines="",
        standards_json={"figure_kinds": list(kinds)},
    )
    db.add(pack)
    await db.commit()
    return pack.slug


# --- Prompt --------------------------------------------------------------------------------------


def test_every_kind_has_a_valid_example():
    assert set(FIGURE_GUIDE) == set(FigureKind.__args__)
    for kind, (_, example) in FIGURE_GUIDE.items():
        assert parse_figure(example, [kind]).kind == kind


def test_builtin_packs_that_draw():
    drawing = {key for key, p in BUILTIN_SUBJECT_PACKS.items() if p.standards.figure_kinds}
    assert drawing == {STEM}


async def test_prompt_lists_only_the_kinds_of_the_pack(db_session, normal_user, monkeypatch):
    slug = await _custom_pack(db_session, normal_user, "circuit")
    model = Model(monkeypatch, _slides_reply({}), APPROVED)

    await _write(db_session, normal_user, subject_pack=slug)

    system = model.calls[0][0]
    assert "* circuit:" in system and '"kind": "circuit"' in system
    for kind in set(FIGURE_GUIDE) - {"circuit"}:
        assert kind not in system


@pytest.mark.parametrize(
    "fields", [{"subject_pack": "general"}, {"include_images": False}], ids=["pack", "no_images"]
)
async def test_no_figures_means_no_mention_and_no_figure(
    db_session, normal_user, monkeypatch, fields
):
    model = Model(monkeypatch, _slides_reply({"figure": GRAPH}), APPROVED)

    slides, _ = await _write(db_session, normal_user, **fields)

    assert "figure" not in "".join(model.calls[0] + model.calls[1])
    assert len(model.calls) == 2 and slides[0].figure is None


# --- Soạn: thứ tự và kiểm tra thông số -----------------------------------------------------------


async def test_source_image_wins_over_figure(db_session, normal_user, monkeypatch):
    material = await _material(db_session, normal_user)
    key = f"materials/{material.id}/images/a.png"
    await get_private_storage().upload_bytes(key, make_image())
    db_session.add(
        MaterialImage(
            material_id=material.id,
            section_code="sec_01",
            page_label="Page 1",
            storage_key=key,
            width=400,
            height=300,
        )
    )
    await db_session.commit()
    model = Model(
        monkeypatch,
        _slides_reply(
            {"layout": "image_split", "material_image": "img_1", "figure": BAD},
            # Chọn lại hình đã dùng thì slide này không có hình gốc, vẫn được vẽ.
            {"layout": "bullets", "material_image": "img_1", "figure": GRAPH},
        ),
        APPROVED,
    )

    slides, _ = await _write(db_session, normal_user, count=2, material=material)

    assert (slides[0].image_source, slides[0].figure) == ("material", None)
    assert slides[1].figure.kind == "function_graph"
    assert len(model.calls) == 2  # figure sai của slide có hình tài liệu không cần sửa
    assert '"x_max":1' not in model.calls[1][1]  # và không bị đem đi đối chiếu


@pytest.mark.parametrize("layout", ["title", "two_column"])
async def test_layout_without_image_drops_figure(db_session, normal_user, monkeypatch, layout):
    model = Model(monkeypatch, _slides_reply({"layout": layout, "figure": GRAPH}), APPROVED)

    slides, _ = await _write(db_session, normal_user)

    assert slides[0].figure is None
    assert "x^2" not in model.calls[1][1]


async def test_bad_figures_are_repaired_in_one_call(db_session, normal_user, monkeypatch):
    model = Model(
        monkeypatch,
        _slides_reply({"figure": BAD}, {"figure": "đồ thị"}, {"figure": GRAPH}),
        APPROVED,
        {"figures": [{"index": 0, "figure": GRAPH}, {"index": 1, "figure": INCLINE}]},
    )

    slides, _ = await _write(db_session, normal_user, count=3)

    assert len(model.calls) == 3
    assert "x_max phải lớn hơn x_min" in model.calls[2][1]
    assert [s.figure.kind for s in slides] == ["function_graph", "force_diagram", "function_graph"]
    assert [s.grounding_status for s in slides] == ["needs_review", "needs_review", "grounded"]
    assert slides[0].grounding_issues == [REPAIRED_FIGURE_ISSUE]


@pytest.mark.parametrize(
    "repair",
    [
        {"figures": [{"index": 0, "figure": BAD}]},
        {"figures": [{"index": 0, "figure": None}]},
        {"figures": "hỏng"},
        RuntimeError("LLM down"),
    ],
    ids=["still_bad", "gave_up", "bad_json", "call_failed"],
)
async def test_unrepairable_figure_leaves_a_placeholder(
    db_session, normal_user, monkeypatch, repair
):
    Model(monkeypatch, _slides_reply({"figure": BAD, "image_hint": "Đồ thị"}), APPROVED, repair)

    slides, trace = await _write(db_session, normal_user)

    assert (slides[0].figure, slides[0].image_hint) == (None, "Đồ thị")
    assert [t["action"] for t in trace if t["agent"] == "FigureCheck"] == ["figure_dropped"]


async def test_kind_outside_the_pack_is_rejected(db_session, normal_user, monkeypatch):
    slug = await _custom_pack(db_session, normal_user, "circuit")
    Model(monkeypatch, _slides_reply({"figure": GRAPH}), APPROVED, {"figures": []})

    slides, _ = await _write(db_session, normal_user, subject_pack=slug)

    assert (slides[0].figure, slides[0].image_hint) == (None, "Slide 1")


async def test_cancel_during_repair_is_not_swallowed(db_session, normal_user, monkeypatch):
    Model(monkeypatch, _slides_reply({"figure": BAD}), APPROVED, asyncio.CancelledError())

    with pytest.raises(asyncio.CancelledError):
        await _write(db_session, normal_user)


async def test_critic_checks_figure_numbers(db_session, normal_user, monkeypatch):
    issue = "Góc 30 độ trong hình không có trong tài liệu"
    model = Model(
        monkeypatch,
        _slides_reply({"figure": INCLINE}),
        {"approved": False, "score": 5, "grounding_ok": False, "issues": [issue]},
    )

    slides, _ = await _write(db_session, normal_user)

    system, user = model.calls[1]
    assert "Trường `figure`" in system and '"angle_degrees":30' in user
    assert (slides[0].grounding_status, slides[0].grounding_issues) == ("needs_review", [issue])


async def test_rewrite_checks_the_kept_figure_without_asking_for_one(
    db_session, normal_user, monkeypatch
):
    material = await _material(db_session, normal_user)
    lecture = Lecture(
        user_id=normal_user.id,
        material_id=material.id,
        title="Lực",
        subject_pack=STEM,
        language="vi",
        include_images=True,
    )
    slide = SlideSpec(slide_number=1, title="Lực", figure=INCLINE, source_section_ids=["sec_01"])
    model = Model(monkeypatch, _slides_reply({"figure": GRAPH}), APPROVED)

    async def ignore(event: str, data: dict) -> None:
        pass

    new, _ = await LectureComposer().rewrite_slide(
        db=db_session,
        lecture=lecture,
        slide=slide,
        previous_title=None,
        next_title=None,
        on_event=ignore,
    )

    assert "Các loại" not in model.calls[0][0] and "* force_diagram" not in model.calls[0][0]
    assert '"angle_degrees":30' in model.calls[1][1] and "x^2" not in model.calls[1][1]
    assert new.figure is None  # worker giữ figure cũ


async def test_mock_puts_a_figure_on_the_second_slide(db_session, normal_user):
    slides, _ = await _write(db_session, normal_user, count=3)

    assert [bool(s.figure) for s in slides] == [False, True, False]


# --- Lần chạy slides -----------------------------------------------------------------------------


def _fake_drafts(monkeypatch: pytest.MonkeyPatch, *figures: Any) -> None:
    async def draft(self: LectureComposer, **kwargs: Any) -> ChapterSlidesDraft:
        return ChapterSlidesDraft(
            slides=[SlideDraft(title=f"S{i}", figure=f) for i, f in enumerate(figures, start=1)]
        )

    async def review(self: LectureComposer, **kwargs: Any) -> CriticReview:
        return CriticReview(**APPROVED)

    monkeypatch.setattr(LectureComposer, "_draft_chapter_slides", draft)
    monkeypatch.setattr(LectureComposer, "_review_chapter", review)


async def _stem_lecture(sessions: Sessions, user: User, count: int) -> Lecture:  # noqa: F811
    return await _committed_lecture(
        sessions,
        user,
        subject_pack=STEM,
        include_images=True,
        outline_json=[_section(slide_count=count)],
    )


async def test_run_draws_figures(
    worker: Sessions,  # noqa: F811
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    renders: list[Figure],
):
    _fake_drafts(monkeypatch, GRAPH, GRAPH, INCLINE)
    lecture = await _stem_lecture(worker, committed_user, 3)

    assert await _run(worker, lecture) == "completed"

    slides = (await _reload(worker, lecture))[0].deck_json["slides"]
    assert [s["image_source"] for s in slides] == ["drawn"] * 3
    assert len(renders) == 2  # hai slide cùng thông số chỉ vẽ một lần
    name = figure_file_name(FIGURE.validate_python(GRAPH))
    assert slides[0]["image_key"] == f"lectures/{lecture.id}/visuals/{name}"
    assert await get_private_storage().download_bytes(slides[0]["image_key"]) == PNG
    assert any(data.get("message") == "Đang vẽ hình khoa học..." for _, data in events.sent)


@pytest.mark.parametrize(
    "error", [FigureError("Máy chủ chưa cài công cụ vẽ hình (Tectonic)."), OSError("đĩa đầy")]
)
async def test_run_survives_a_figure_that_cannot_be_drawn(
    worker: Sessions,  # noqa: F811
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
):
    async def render(figure: Figure) -> bytes:
        if figure.kind == "force_diagram":
            raise error
        return PNG

    monkeypatch.setattr(slide_images, "render_figure", render)
    _fake_drafts(monkeypatch, INCLINE, GRAPH)
    lecture = await _stem_lecture(worker, committed_user, 2)

    assert await _run(worker, lecture) == "completed"

    failed, drawn = (await _reload(worker, lecture))[0].deck_json["slides"]
    assert (failed["figure"], failed["image_key"], failed["image_source"]) == (None, None, None)
    assert failed["image_hint"] == "S1"
    assert drawn["image_source"] == "drawn"
    async with worker() as db:
        job = await db.scalar(select(LectureJob).where(LectureJob.lecture_id == lecture.id))
        assert [t["action"] for t in job.agent_trace if t["agent"] == "FigureRenderer"] == [
            "figure_failed"
        ]


async def test_run_stopped_before_drawing_does_not_draw(
    worker: Sessions,  # noqa: F811
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    renders: list[Figure],
):
    _fake_drafts(monkeypatch, GRAPH)
    lecture = await _stem_lecture(worker, committed_user, 1)
    write = LectureComposer.write_slides

    async def cancel_after_writing(self: LectureComposer, **kwargs: Any):
        result = await write(self, **kwargs)
        async with worker() as db:
            job = await db.scalar(select(LectureJob).where(LectureJob.lecture_id == lecture.id))
            await runs.cancel_run(db, lecture_id=lecture.id, job_id=job.id)
        return result

    monkeypatch.setattr(LectureComposer, "write_slides", cancel_after_writing)

    assert await _run(worker, lecture) == "stopped"
    assert renders == []


async def test_cancel_while_drawing_is_not_swallowed(monkeypatch: pytest.MonkeyPatch):
    async def render(figure: Figure) -> bytes:
        raise asyncio.CancelledError

    monkeypatch.setattr(slide_images, "render_figure", render)
    slide = SlideSpec(slide_number=1, title="S", figure=GRAPH)

    with pytest.raises(asyncio.CancelledError):
        await slides_worker.draw_figures(None, [slide])


# --- PUT .../figure ------------------------------------------------------------------------------


def _deck(*slides: dict) -> dict:
    return {
        "deck_title": "Bộ",
        "slides": [
            {"slide_id": f"s{i}", "slide_number": i, "title": f"Slide {i}"} | s
            for i, s in enumerate(slides or ({},), start=1)
        ],
    }


async def _lecture(db: AsyncSession, user: User, *slides: dict) -> Lecture:
    lecture = Lecture(
        user_id=user.id, title="Bài", deck_json=_deck(*slides), status=LectureStatus.SLIDES_READY
    )
    db.add(lecture)
    await db.commit()
    return lecture


async def _put(
    client: httpx.AsyncClient,
    headers: dict,
    lecture: Lecture,
    figure: dict,
    *,
    version: int = 1,
    slide_id: str = "s1",
) -> httpx.Response:
    return await client.put(
        f"{LECTURES}/{lecture.id}/slides/{slide_id}/figure",
        headers=headers,
        json={"content_version": version, "figure": figure},
    )


async def test_new_angle_redraws_for_free_and_makes_narration_stale(
    client, db_session, normal_user, user_headers, renders
):
    lecture = await _lecture(db_session, normal_user, {"layout": "image_split"}, {})
    first = await _put(client, user_headers, lecture, INCLINE)
    assert first.status_code == 200, first.text
    before = first.json()["deck"]["slides"][0]
    assert (before["image_source"], before["teacher_edited"]) == ("drawn", True)
    # Giáo viên xác nhận lời đọc đang khớp với hình góc 30.
    detail = first.json()
    keys = ("slide_id", "layout", "title")
    sent = [{k: s[k] for k in keys} for s in detail["deck"]["slides"]]
    sent[0]["narration_script"] = "Mặt nghiêng 30 độ."
    saved = await client.patch(
        f"{LECTURES}/{lecture.id}/deck",
        headers=user_headers,
        json={"content_version": 2, "deck_title": "Bộ", "slides": sent},
    )
    assert saved.json()["stale_narration_slide_ids"] == []

    response = await _put(client, user_headers, lecture, INCLINE | {"angle_degrees": 45}, version=3)

    body = response.json()
    after = body["deck"]["slides"][0]
    assert after["figure"]["angle_degrees"] == 45
    assert after["image_key"] != before["image_key"]
    assert after["image_url"]
    assert (body["content_version"], body["stale_narration_slide_ids"]) == (4, ["s1"])
    assert [f.angle_degrees for f in renders] == [30, 45]
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == 30


@pytest.mark.parametrize(
    ("figure", "field"),
    [
        (INCLINE | {"angle_degrees": 95}, "angle_degrees"),
        (GRAPH | {"expression": "__import__('os')"}, "expression"),
        (INCLINE | {"angle_degrees": 0}, "angle_degrees"),
        (GRAPH | {"color": "red"}, "color"),
    ],
)
async def test_invalid_figure_names_the_field(
    client, db_session, normal_user, user_headers, renders, figure, field
):
    lecture = await _lecture(db_session, normal_user)

    response = await _put(client, user_headers, lecture, figure)

    assert response.status_code == 422
    error = response.json()["detail"][0]
    assert error["loc"][:2] == ["body", "figure"]
    assert field in error["loc"] or field in error["msg"]
    assert renders == []


async def test_render_error_is_422_and_keeps_the_old_picture(
    client, db_session, normal_user, user_headers, monkeypatch
):
    async def render(figure: Figure) -> bytes:
        raise FigureError("Không vẽ được hình này.")

    monkeypatch.setattr(slide_images, "render_figure", render)
    lecture = await _lecture(db_session, normal_user, {"image_key": "old", "image_source": "ai"})

    response = await _put(client, user_headers, lecture, GRAPH)

    assert response.status_code == 422
    assert response.json()["detail"][0] == {
        "type": "value_error",
        "loc": ["body", "figure"],
        "msg": "Không vẽ được hình này.",
    }
    await db_session.refresh(lecture)
    assert lecture.deck_json["slides"][0]["image_key"] == "old"
    assert lecture.content_version == 1


@pytest.mark.parametrize("layout", ["title", "two_column"])
async def test_layout_without_image_is_422(
    client, db_session, normal_user, user_headers, renders, layout
):
    lecture = await _lecture(db_session, normal_user, {"layout": layout})

    response = await _put(client, user_headers, lecture, GRAPH)

    assert response.status_code == 422 and response.json()["detail"][0]["loc"][-1] == "figure"
    assert renders == []


async def test_put_rejects_stale_version_unknown_slide_and_strangers(
    client, db_session, normal_user, user_headers, admin_headers, renders
):
    lecture = await _lecture(db_session, normal_user)

    stale = await _put(client, user_headers, lecture, GRAPH, version=0)
    unknown = await _put(client, user_headers, lecture, GRAPH, slide_id="s9")
    stranger = await _put(client, admin_headers, lecture, GRAPH)

    assert (stale.status_code, stale.json()["detail"]["code"]) == (409, "version_conflict")
    assert (unknown.status_code, stranger.status_code) == (404, 404)
    assert renders == []


@pytest.mark.parametrize(
    ("kind", "targets"), [(RunKind.SLIDES, None), (RunKind.SLIDE_REWRITE, ["s1"])]
)
@pytest.mark.parametrize("while_drawing", [False, True], ids=["before", "while_drawing"])
async def test_put_is_locked_while_ai_writes(
    client, db_session, normal_user, user_headers, monkeypatch, kind, targets, while_drawing
):
    lecture = await _lecture(db_session, normal_user)

    async def start_job() -> None:
        db_session.add(
            LectureJob(
                lecture_id=lecture.id,
                user_id=normal_user.id,
                kind=kind,
                target_slide_ids=targets,
            )
        )
        await db_session.commit()

    async def render(figure: Figure) -> bytes:
        assert while_drawing, "không được vẽ khi AI đang ghi"
        await start_job()
        return PNG

    monkeypatch.setattr(slide_images, "render_figure", render)
    if not while_drawing:
        await start_job()

    response = await _put(client, user_headers, lecture, GRAPH)

    assert (response.status_code, response.json()["detail"]["code"]) == (409, "content_locked")
    await db_session.refresh(lecture)
    assert lecture.deck_json["slides"][0].get("image_key") is None


async def test_edit_made_while_drawing_is_not_overwritten(
    client, db_session, normal_user, user_headers, monkeypatch
):
    lecture = await _lecture(db_session, normal_user)

    async def render(figure: Figure) -> bytes:
        await db_session.execute(
            update(Lecture).where(Lecture.id == lecture.id).values(content_version=2)
        )
        await db_session.commit()
        return PNG

    monkeypatch.setattr(slide_images, "render_figure", render)

    response = await _put(client, user_headers, lecture, GRAPH)

    assert (response.status_code, response.json()["detail"]["code"]) == (409, "version_conflict")


async def test_row_is_not_locked_while_drawing(
    real_sessions: Sessions, committed_user: User, monkeypatch: pytest.MonkeyPatch
):
    lecture = await _committed_lecture(real_sessions, committed_user, deck_json=_deck())

    async def render(figure: Figure) -> bytes:
        async with real_sessions() as other:
            await other.execute(
                text("SELECT id FROM lectures WHERE id = :id FOR UPDATE NOWAIT"),
                {"id": lecture.id},
            )
        return PNG

    monkeypatch.setattr(slide_images, "render_figure", render)
    body = slide_images.UpdateFigureRequest(content_version=lecture.content_version, figure=GRAPH)

    async with real_sessions() as db:
        saved = await slide_images.update_figure(db, lecture.id, "s1", body)

    assert saved.deck_json["slides"][0]["image_source"] == "drawn"


# --- Gỡ hình, nhân bản ---------------------------------------------------------------------------


async def test_removing_one_figure_keeps_the_other_slide(
    client, db_session, normal_user, user_headers, renders
):
    lecture = await _lecture(db_session, normal_user, {}, {})
    await _put(client, user_headers, lecture, GRAPH)
    await _put(client, user_headers, lecture, GRAPH, version=2, slide_id="s2")

    response = await client.delete(
        f"{LECTURES}/{lecture.id}/slides/s1/image", headers=user_headers
    )

    removed, kept = response.json()["deck"]["slides"]
    assert (removed["figure"], removed["image_key"]) == (None, None)
    assert kept["figure"]["expression"] == "x^2"
    assert await get_private_storage().download_bytes(kept["image_key"]) == PNG


async def test_duplicate_keeps_the_drawn_figure(
    client, db_session, normal_user, user_headers, renders
):
    lecture = await _lecture(db_session, normal_user)
    await _put(client, user_headers, lecture, GRAPH)

    response = await client.post(f"{LECTURES}/{lecture.id}/duplicate", headers=user_headers)

    copy = response.json()
    slide = copy["deck"]["slides"][0]
    assert (slide["image_source"], slide["figure"]["expression"]) == ("drawn", "x^2")
    assert slide["image_key"].startswith(f"lectures/{copy['id']}/")
    assert await get_private_storage().download_bytes(slide["image_key"]) == PNG


# --- Vẽ thật -------------------------------------------------------------------------------------


@pytest.mark.skipif(
    not shutil.which(settings.TECTONIC_BIN) and not os.environ.get("REQUIRE_TECTONIC"),
    reason="Máy chưa cài Tectonic",
)
async def test_put_draws_a_real_png(client, db_session, normal_user, user_headers):
    lecture = await _lecture(db_session, normal_user)

    response = await _put(client, user_headers, lecture, GRAPH)

    assert response.status_code == 200, response.text
    key = response.json()["deck"]["slides"][0]["image_key"]
    assert (await get_private_storage().download_bytes(key)).startswith(b"\x89PNG\r\n")
