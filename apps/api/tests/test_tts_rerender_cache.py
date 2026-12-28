"""Dựng lại video chỉ đọc giọng những slide đã đổi, nhờ audio_hash (PR-PIPE-05)."""

from pathlib import Path

import pytest

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.lectures.models import Lecture, RunKind
from app.domains.lectures.narration import audio_hash
from app.media import SlideDeckSpec, SlideSpec
from app.workers.runs import video as video_worker
from tests.test_narration_and_video import (  # noqa: F401 (queue, rendered, sessions, spoken là fixture)
    Sessions,
    _deck,
    _get,
    _lecture,
    _start,
    queue,
    rendered,
    sessions,
    spoken,
)

SCRIPTS = ("Một", "Hai", "Ba", "Bốn")
VIDEO = {"voice": "vi-male-1", "speech_rate": 1.1}


async def _build(sessions: Sessions, lecture: Lecture, video: dict) -> list[SlideSpec]:  # noqa: F811
    """Dựng video, trả các slide đã lưu trong lần chạy đó."""
    job = await _start(sessions, lecture, RunKind.VIDEO, {"video": video})
    assert await video_worker.run_video({}, str(job.id)) == "completed"
    return SlideDeckSpec.model_validate((await _get(sessions, job)).deck_snapshot).slides


@pytest.fixture
async def lecture(
    sessions: Sessions,  # noqa: F811
    committed_user: User,
    rendered: list[SlideDeckSpec],  # noqa: F811
) -> Lecture:
    """Bài giảng 4 slide, chưa có video. Renderer được thay bằng bản giả."""
    async with sessions() as db:
        return await _lecture(db, committed_user, _deck(*SCRIPTS))


def test_audio_hash_is_optional():
    """Slide lưu từ trước khi có audio_hash vẫn mở được."""
    assert SlideSpec(slide_number=1, title="Ý 1").audio_hash is None


def test_audio_hash_covers_script_voice_and_speed():
    options = {"voice": "vi-male-1", "language": "vi", "speech_rate": 1.1}
    original = audio_hash("Ba", **options)

    assert audio_hash("Ba", **options) == original
    assert audio_hash("Ba mới", **options) != original
    assert audio_hash("Ba", **options | {"voice": "vi-female-1"}) != original
    assert audio_hash("Ba", **options | {"speech_rate": 1.2}) != original


async def test_unchanged_lecture_is_not_voiced_again(
    sessions: Sessions,  # noqa: F811
    lecture: Lecture,
    spoken: list[str],  # noqa: F811
):
    first = await _build(sessions, lecture, VIDEO)
    assert sorted(spoken) == sorted(SCRIPTS)
    spoken.clear()

    second = await _build(sessions, lecture, VIDEO)

    assert spoken == []
    assert [s.audio_key for s in second] == [s.audio_key for s in first]


async def test_only_the_edited_slide_is_voiced_again(
    sessions: Sessions,  # noqa: F811
    lecture: Lecture,
    spoken: list[str],  # noqa: F811
):
    first = await _build(sessions, lecture, VIDEO)
    spoken.clear()
    async with sessions() as db:
        edited = await db.get_one(Lecture, lecture.id)
        edited.deck_json = _deck("Một", "Hai", "Ba mới", "Bốn")
        await db.commit()

    second = await _build(sessions, lecture, VIDEO)

    assert spoken == ["Ba mới"]
    changed = [
        new.slide_id
        for old, new in zip(first, second, strict=True)
        if new.audio_hash != old.audio_hash
    ]
    assert changed == ["s3"]


@pytest.mark.parametrize("change", [{"voice": "vi-female-1"}, {"speech_rate": 1.2}])
async def test_new_voice_or_speed_voices_every_slide_again(
    sessions: Sessions,  # noqa: F811
    lecture: Lecture,
    spoken: list[str],  # noqa: F811
    change: dict,
):
    await _build(sessions, lecture, VIDEO)
    spoken.clear()

    await _build(sessions, lecture, VIDEO | change)

    assert sorted(spoken) == sorted(SCRIPTS)


async def test_slide_is_voiced_again_when_its_audio_is_gone(
    sessions: Sessions,  # noqa: F811
    lecture: Lecture,
    spoken: list[str],  # noqa: F811
):
    """audio_hash khớp nhưng không tải lại được file thì phải đọc lại, không làm hỏng video."""
    first = await _build(sessions, lecture, VIDEO)
    spoken.clear()
    (Path(settings.LOCAL_PRIVATE_STORAGE_DIR) / first[2].audio_key).unlink()

    await _build(sessions, lecture, VIDEO)

    assert spoken == ["Ba"]
