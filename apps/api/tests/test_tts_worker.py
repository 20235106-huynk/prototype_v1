"""Worker giọng đọc: đọc từng câu và trả mốc thời gian. VieNeu là bản giả."""

import base64
import importlib.util
import io
import sys
import wave
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np
import pytest

from app.core.config import settings
from app.core.vast import VastClient
from app.media.tts import TTSService
from tests.conftest import needs_ffmpeg

WORKER = Path(__file__).parents[3] / "infra/vast/tts_worker/handler.py"
RATE = 48_000
# Mỗi câu: (số giây, biên độ). Câu không có ở đây thì không ra tiếng.
VOICED = {
    "Xin chào các em.": (1.0, 0.5),
    "Hôm nay ta học quang hợp.": (2.0, 0.5),
    "Câu rất to.": (1.0, 2.0),
    "Câu vừa phải.": (1.0, 1.0),
}
HELLO, LESSON, LOUD, MEDIUM = VOICED


class FakeVieneu:
    sample_rate = RATE

    def __init__(self, **_options: Any) -> None:
        self.single: list[str] = []
        self.batches: list[tuple[list[str], str]] = []

    @staticmethod
    def _speak(text: str) -> np.ndarray:
        seconds, level = VOICED.get(text, (0.0, 0.0))
        return np.full(int(seconds * RATE), level, dtype=np.float32)

    def infer(self, text: str, *, voice: str) -> np.ndarray:
        self.single.append(text)
        return self._speak(text)

    def infer_batch(self, texts: list[str], *, voice: str) -> list[np.ndarray]:
        self.batches.append((list(texts), voice))
        return [self._speak(text) for text in texts]


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    def pause_pad_samples(_before: Any, _after: Any, sample_rate: int, pause_s: float) -> int:
        return int(sample_rate * pause_s)

    core_utils = SimpleNamespace(pause_pad_samples=pause_pad_samples)
    monkeypatch.setitem(sys.modules, "vieneu", SimpleNamespace(Vieneu=FakeVieneu))
    monkeypatch.setitem(sys.modules, "vieneu_utils", SimpleNamespace(core_utils=core_utils))
    monkeypatch.setitem(sys.modules, "vieneu_utils.core_utils", core_utils)
    spec = importlib.util.spec_from_file_location("tts_worker_handler", WORKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(worker: ModuleType, **job: Any) -> dict[str, Any]:
    return worker.handler(job)


def _samples(output: dict[str, Any]) -> np.ndarray:
    assert "audio_base64" in output, output
    with wave.open(io.BytesIO(base64.b64decode(output["audio_base64"]))) as wav:
        return np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2") / 32767


def _spans(output: dict[str, Any]) -> list[tuple[float, float]]:
    assert "segments" in output, output.keys()
    return [(mark["start"], mark["end"]) for mark in output["segments"]]


def test_each_sentence_gets_its_own_time(worker: ModuleType):
    output = _run(worker, text="cả đoạn", sentences=[HELLO, LESSON], voice="vi-male-1")

    assert worker.TTS.batches == [([HELLO, LESSON], worker.VOICES["vi-male-1"])]
    assert worker.TTS.single == []
    assert _spans(output) == [(0.0, 1.0), (1.5, 3.5)]
    audio = _samples(output)
    assert len(audio) == 3.5 * RATE
    assert np.all(audio[RATE : int(1.5 * RATE)] == 0)  # khoảng nghỉ giữa hai câu
    assert (output["format"], output["sample_rate"]) == ("wav", RATE)


@needs_ffmpeg
async def test_compressed_voice_is_the_same_sound(
    worker: ModuleType, monkeypatch: pytest.MonkeyPatch
):
    """App xin FLAC để tải nhanh, rồi đổi lại đúng WAV mà worker đã đọc."""
    jobs: list[dict[str, Any]] = []

    async def run(_client: VastClient, payload: dict[str, Any], **_options: Any) -> dict[str, Any]:
        jobs.append(payload)
        return worker.handler(payload)

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "vast")
    monkeypatch.setattr(VastClient, "run_and_wait", run)
    speech = await TTSService().synthesize(text=HELLO, sentences=[HELLO, LESSON])

    [job] = jobs
    packed = worker.handler(job)
    plain = worker.handler(job | {"format": "wav"})
    assert (packed["format"], plain["format"]) == ("flac", "wav")
    assert len(packed["audio_base64"]) < len(plain["audio_base64"]) / 2
    assert packed["segments"] == plain["segments"]
    assert (speech.ext, speech.data) == ("wav", base64.b64decode(plain["audio_base64"]))


def test_sentences_alone_are_enough(worker: ModuleType):
    assert _spans(_run(worker, sentences=[HELLO])) == [(0.0, 1.0)]


def test_times_follow_the_reading_speed(worker: ModuleType, monkeypatch: pytest.MonkeyPatch):
    calls: list[float] = []

    def change_speed(waveform: np.ndarray, _rate: int, speed: float) -> np.ndarray:
        calls.append(speed)
        return waveform[: int(len(waveform) / speed)]

    monkeypatch.setattr(worker, "_change_speed", change_speed)

    output = _run(worker, sentences=[HELLO, LESSON], speed=1.25)

    assert calls == [1.25]  # một lần cho cả đoạn
    assert _spans(output) == [(0.0, 0.8), (1.2, 2.8)]


@needs_ffmpeg
def test_times_stay_inside_the_sped_up_audio(worker: ModuleType):
    output = _run(worker, sentences=[HELLO, LESSON], speed=1.3)

    (_, first_end), (second_start, second_end) = _spans(output)
    duration = len(_samples(output)) / RATE
    assert first_end < second_start < second_end <= duration + 0.0005
    assert second_end == pytest.approx(3.5 / 1.3, abs=0.05)


def test_loudness_is_limited_for_the_whole_passage(worker: ModuleType):
    audio = _samples(_run(worker, sentences=[LOUD, MEDIUM]))

    # Hạ từng câu riêng thì câu nhỏ bỗng to bằng câu lớn.
    assert audio[: RATE // 2].max() == pytest.approx(0.95, abs=0.001)
    assert audio[-RATE // 2 :].max() == pytest.approx(0.475, abs=0.001)


def test_silent_sentence_keeps_its_place(worker: ModuleType):
    spans = _spans(_run(worker, sentences=[HELLO, "…", LESSON]))

    assert len(spans) == 3
    assert spans[0] == (0.0, 1.0)
    assert spans[1][0] == spans[1][1]
    assert spans[0][1] <= spans[1][0] <= spans[2][0]
    assert spans[2] == (1.5, 3.5)  # chỉ nghỉ một lần


def test_nothing_to_read_is_an_error(worker: ModuleType):
    assert "error" in _run(worker, sentences=["…", "?"])


@pytest.mark.parametrize("sentences", [[], "Xin chào.", {"a": 1}, [HELLO, 1], [None]])
def test_bad_sentences_are_refused(worker: ModuleType, sentences: Any):
    output = _run(worker, text=HELLO, sentences=sentences)

    assert "error" in output
    assert (worker.TTS.single, worker.TTS.batches) == ([], [])


def test_old_jobs_with_only_text_still_work(worker: ModuleType):
    output = _run(worker, text=HELLO)

    assert (worker.TTS.single, worker.TTS.batches) == ([HELLO], [])
    assert output.keys() == {"audio_base64", "format", "sample_rate"}
    assert len(_samples(output)) == RATE
    assert "error" in _run(worker, text="  ")
