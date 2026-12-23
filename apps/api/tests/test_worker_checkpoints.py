"""Worker tắt giữa chừng rồi ARQ chạy lại: không làm lại phần đã tốn tiền (PR-CORE-04)."""

import asyncio
import uuid
from collections import Counter
from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import Any

import httpx
import pytest
from arq import Worker, create_pool
from arq.connections import ArqRedis, RedisSettings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.database import get_db
from app.core.storage import get_storage
from app.domains.auth.models import User
from app.domains.credits.models import CreditTransaction
from app.domains.lectures import runs
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import (
    Lecture,
    LectureJob,
    LectureJobStatus,
    LectureStatus,
    RunKind,
)
from app.domains.lectures.source import narration_source_hash
from app.domains.materials.models import MaterialSection
from app.main import app
from app.media import (
    FFmpegVideoAssembler,
    ImageGenService,
    RemotionClient,
    SlideDeckSpec,
    SlideRenderer,
    TTSService,
)
from app.workers import common
from app.workers.runs import image as image_worker
from app.workers.runs import slides as slides_worker
from app.workers.runs import video as video_worker
from tests.conftest import auth_headers
from tests.sample_files import make_image
from tests.test_outline_flow import _committed_lecture
from tests.test_slides_run import OUTLINE

Sessions = async_sessionmaker[AsyncSession]


class FakePool:
    async def enqueue_job(self, *_args: Any, **_options: Any) -> None: ...


@pytest.fixture(autouse=True)
def sessions(monkeypatch: pytest.MonkeyPatch, real_sessions: Sessions) -> Sessions:
    """Worker dùng DB thật; hàng đợi và sự kiện là giả."""

    async def get_pool() -> FakePool:
        return FakePool()

    async def publish(*_args: Any) -> None: ...

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    monkeypatch.setattr(runs, "publish_lecture_event", publish)
    monkeypatch.setattr(common, "publish_lecture_event", publish)
    for module in (common, image_worker, slides_worker, video_worker):
        monkeypatch.setattr(module, "AsyncSessionLocal", real_sessions)
    return real_sessions


async def _start(sessions: Sessions, lecture: Lecture, kind: RunKind, **options: Any) -> uuid.UUID:
    async with sessions() as db:
        job = await runs.start_run(db, lecture_id=lecture.id, kind=kind, **options)
        return job.id


async def _shut_down_at(
    reached: asyncio.Event, run: Callable[..., Awaitable[str]], job_id: uuid.UUID
) -> None:
    """Chạy tới `reached` rồi hủy như ARQ làm khi worker nhận SIGTERM."""
    task = asyncio.create_task(run({}, str(job_id)))
    async with asyncio.timeout(10):
        await reached.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def _reload(sessions: Sessions, job_id: uuid.UUID) -> tuple[Lecture, LectureJob, list[int]]:
    """Bài giảng, lần chạy và các giao dịch credit của lần chạy."""
    async with sessions() as db:
        job = await db.get_one(LectureJob, job_id)
        amounts = await db.scalars(
            select(CreditTransaction.amount).where(CreditTransaction.lecture_job_id == job_id)
        )
        return await db.get_one(Lecture, job.lecture_id), job, list(amounts)


# --- slides ---


@pytest.fixture
def llm_calls(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    calls: Counter[str] = Counter()

    def count(name: str) -> None:
        original = getattr(LectureComposer, name)

        async def counted(self: LectureComposer, **kwargs: Any) -> Any:
            calls[name] += 1
            return await original(self, **kwargs)

        monkeypatch.setattr(LectureComposer, name, counted)

    count("propose_outline")
    count("write_slides")
    return calls


async def _shut_down_after_writing(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, user: User, *, quick: bool = False
) -> uuid.UUID:
    """Lần chạy `slides` đã soạn xong chữ thì worker tắt, chưa kịp ghi vào bài."""
    lecture = await _committed_lecture(sessions, user, outline_json=None if quick else OUTLINE)
    job_id = await _start(
        sessions, lecture, RunKind.SLIDES, cost=10, run_input={"propose_outline": quick}
    )
    reached = asyncio.Event()

    async def hang(*_args: Any) -> bool:
        reached.set()
        await asyncio.Event().wait()
        return True

    with monkeypatch.context() as patch:
        patch.setattr(slides_worker, "finish_run", hang)
        await _shut_down_at(reached, slides_worker.run_slides, job_id)
    return job_id


@pytest.mark.parametrize("quick", [False, True])
async def test_slides_rerun_continues_from_the_draft(
    monkeypatch: pytest.MonkeyPatch,
    sessions: Sessions,
    committed_user: User,
    llm_calls: Counter[str],
    quick: bool,
):
    job_id = await _shut_down_after_writing(monkeypatch, sessions, committed_user, quick=quick)
    lecture, job, _ = await _reload(sessions, job_id)
    draft = job.deck_snapshot
    assert lecture.deck_json is None
    assert draft["deck"]["slides"]

    assert await slides_worker.run_slides({}, str(job_id)) == "completed"

    assert llm_calls == Counter(write_slides=1, propose_outline=int(quick))
    lecture, job, amounts = await _reload(sessions, job_id)
    assert lecture.deck_json["slides"] == draft["deck"]["slides"]
    assert lecture.outline_json == draft["outline"]
    assert (lecture.content_version, lecture.status) == (2, LectureStatus.SLIDES_READY)
    assert job.agent_trace == draft["trace"]
    assert job.deck_snapshot is None
    assert amounts == [-10]


async def test_draft_is_not_shown_as_slides(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    job_id = await _shut_down_after_writing(monkeypatch, sessions, committed_user)
    lecture, job, _ = await _reload(sessions, job_id)

    async def real_db() -> AsyncGenerator[AsyncSession, None]:
        async with sessions() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, real_db)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        response = await http.get(
            f"/api/v1/lectures/{lecture.id}", headers=auth_headers(committed_user)
        )

    body = response.json()
    assert (response.status_code, body["deck"], body["latest_video"]) == (200, None, None)
    assert body["active_run"]["id"] == str(job_id)
    assert job.deck_snapshot["deck"]["slides"][0]["slide_id"] not in response.text


async def _change_title(db: AsyncSession, lecture: Lecture) -> None:
    lecture.title = "Hô hấp"


async def _change_outline(db: AsyncSession, lecture: Lecture) -> None:
    lecture.outline_json = OUTLINE[:2]


async def _change_options(db: AsyncSession, lecture: Lecture) -> None:
    lecture.render_options = {"slide": {"detail_level": "detailed"}}


async def _change_material(db: AsyncSession, lecture: Lecture) -> None:
    section = await db.scalar(
        select(MaterialSection).where(MaterialSection.material_id == lecture.material_id).limit(1)
    )
    section.content = "Nội dung đọc lại."


@pytest.mark.parametrize(
    "change", [_change_title, _change_outline, _change_options, _change_material]
)
async def test_draft_from_other_input_is_dropped(
    monkeypatch: pytest.MonkeyPatch,
    sessions: Sessions,
    committed_user: User,
    llm_calls: Counter[str],
    change: Callable[[AsyncSession, Lecture], Awaitable[None]],
):
    job_id = await _shut_down_after_writing(monkeypatch, sessions, committed_user)
    async with sessions() as db:
        job = await db.get_one(LectureJob, job_id)
        await change(db, await db.get_one(Lecture, job.lecture_id))
        await db.commit()

    assert await slides_worker.run_slides({}, str(job_id)) == "completed"

    assert llm_calls["write_slides"] == 2
    assert (await _reload(sessions, job_id))[2] == [-10]


async def test_cancelled_run_does_not_come_back(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User
):
    job_id = await _shut_down_after_writing(monkeypatch, sessions, committed_user)
    lecture, _, _ = await _reload(sessions, job_id)
    async with sessions() as db:
        await runs.cancel_run(db, lecture_id=lecture.id, job_id=job_id)

    assert await slides_worker.run_slides({}, str(job_id)) == "skipped"
    with pytest.raises(common.RunStopped):
        await common.save_checkpoint(job_id, lambda job: setattr(job, "deck_snapshot", {}))

    lecture, job, amounts = await _reload(sessions, job_id)
    assert (job.status, lecture.deck_json) == (LectureJobStatus.CANCELLED, None)
    assert job.deck_snapshot != {}
    assert amounts == [-10]


# --- image, chạy bằng ARQ và Redis thật ---


def _deck(count: int, **fields: Any) -> SlideDeckSpec:
    slides = [
        {"slide_id": f"s{n}", "slide_number": n, "title": f"Ý {n}"} | fields
        for n in range(1, count + 1)
    ]
    deck = SlideDeckSpec.model_validate({"deck_title": "Quang hợp", "slides": slides})
    for slide in deck.slides:
        slide.narration_source_hash = narration_source_hash(slide)
    return deck


async def _lecture_with(sessions: Sessions, user: User, deck: SlideDeckSpec) -> Lecture:
    return await _committed_lecture(
        sessions,
        user,
        deck_json=deck.model_dump(mode="json"),
        status=LectureStatus.SLIDES_READY,
    )


@pytest.fixture
async def queue(monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[ArqRedis, None]:
    """Hàng đợi ARQ thật, tên riêng để không đụng hàng đợi khác trên cùng Redis."""
    pool = await create_pool(
        RedisSettings.from_dsn(settings.REDIS_URL), default_queue_name=f"test:{uuid.uuid4()}"
    )

    async def get_pool() -> ArqRedis:
        return pool

    monkeypatch.setattr(runs, "get_arq_pool", get_pool)
    yield pool
    await pool.delete(pool.default_queue_name)
    await pool.aclose()


def _worker(queue: ArqRedis) -> Worker:
    return Worker(
        functions=[image_worker.run_image],
        queue_name=queue.default_queue_name,
        redis_settings=RedisSettings.from_dsn(settings.REDIS_URL),
        handle_signals=False,  # không thay bộ xử lý tín hiệu của pytest
        poll_delay=0.02,
        keep_result=0,
        burst=True,
    )


async def test_arq_reruns_an_interrupted_run_and_skips_drawn_images(
    monkeypatch: pytest.MonkeyPatch, sessions: Sessions, committed_user: User, queue: ArqRedis
):
    lecture = await _lecture_with(sessions, committed_user, _deck(3))
    prompts = {"s1": "một", "s2": "hai", "s3": "ba"}
    job_id = await _start(
        sessions, lecture, RunKind.IMAGE, cost=6, run_input={"prompts": prompts}
    )
    two_saved = asyncio.Event()
    drawn: Counter[str] = Counter()

    async def generate(self: ImageGenService, *, prompt: str, size: str = "") -> bytes:
        drawn[prompt] += 1
        if prompt == "ba" and not two_saved.is_set():
            while len((await _reload(sessions, job_id))[1].run_input.get("image_keys", {})) < 2:
                await asyncio.sleep(0.02)
            two_saved.set()
            await asyncio.Event().wait()
        return make_image()

    monkeypatch.setattr(ImageGenService, "generate_image", generate)

    first = _worker(queue)
    serving = asyncio.create_task(first.async_run())
    async with asyncio.timeout(10):
        await two_saved.wait()
    await first.close()  # hủy job đang chạy như khi nhận SIGTERM
    await asyncio.gather(serving, return_exceptions=True)
    saved, job, amounts = await _reload(sessions, job_id)
    assert (first.jobs_retried, first.jobs_failed) == (1, 0)
    assert (job.status, amounts) == (LectureJobStatus.GENERATING_IMAGES, [-6])
    assert saved.deck_json == lecture.deck_json

    second = _worker(queue)
    async with asyncio.timeout(10):
        assert await second.run_check() == 1
    await second.close()

    assert drawn == Counter({"một": 1, "hai": 1, "ba": 2})
    saved, job, amounts = await _reload(sessions, job_id)
    assert (job.status, amounts) == (LectureJobStatus.COMPLETED, [-6])
    assert [s["image_source"] for s in saved.deck_json["slides"]] == ["ai"] * 3
    assert saved.content_version == 2


# --- video ---


@pytest.mark.parametrize("remotion_works", [True, False], ids=["remotion", "ffmpeg"])
async def test_video_rerun_does_not_voice_again(
    monkeypatch: pytest.MonkeyPatch,
    sessions: Sessions,
    committed_user: User,
    remotion_works: bool,
):
    """Lượt 1 tắt lúc đang dựng; lượt 2 dựng tiếp từ âm thanh đã lưu và vẫn có đủ hình."""
    image_key = await get_storage().upload_bytes(f"test/{uuid.uuid4()}.png", b"hinh")
    deck = _deck(2, image_key=image_key)
    for slide in deck.slides:
        slide.narration_script = f"Lời {slide.slide_id}"
    lecture = await _lecture_with(sessions, committed_user, deck)
    job_id = await _start(
        sessions, lecture, RunKind.VIDEO, cost=None, run_input={"video": {"voice": "vi-male-1"}}
    )
    voiced: list[str] = []
    synthesize = TTSService.synthesize

    async def counted(self: TTSService, *, text: str, **options: Any) -> tuple[bytes, str]:
        voiced.append(text)
        return await synthesize(self, text=text, **options)

    reached = asyncio.Event()
    images: list[bytes | None] = []

    async def render(self: RemotionClient, deck: SlideDeckSpec, render_options: dict) -> bytes:
        if not reached.is_set():
            reached.set()
            await asyncio.Event().wait()
        if not remotion_works:
            raise httpx.ConnectError("renderer is down")
        return b"mp4"

    def draw_png(self: SlideRenderer, **options: Any) -> bytes:
        images.append(options["generated_image_bytes"])
        return b"png"

    async def assemble(self: FFmpegVideoAssembler, segments: list) -> bytes:
        return b"mp4"

    monkeypatch.setattr(TTSService, "synthesize", counted)
    monkeypatch.setattr(RemotionClient, "render_video", render)
    monkeypatch.setattr(SlideRenderer, "render_slide_png", draw_png)
    monkeypatch.setattr(FFmpegVideoAssembler, "assemble", assemble)

    await _shut_down_at(reached, video_worker.run_video, job_id)
    assert await video_worker.run_video({}, str(job_id)) == "completed"

    assert sorted(voiced) == ["Lời s1", "Lời s2"]
    assert images == ([] if remotion_works else [b"hinh", b"hinh"])
    _, job, amounts = await _reload(sessions, job_id)
    assert (job.status, bool(job.video_key)) == (LectureJobStatus.COMPLETED, True)
    assert amounts == [-15]
