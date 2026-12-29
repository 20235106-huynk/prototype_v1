"""Cắt lời đọc thành từng câu và nối các câu lại thành một file WAV."""

import io
import wave
from array import array
from collections.abc import Sequence
from typing import NamedTuple

from app.media.ffmpeg import run_ffmpeg
from app.media.slide_spec import Caption

DEFAULT_SAMPLE_RATE = 24000
# Mẫu nhỏ hơn mức này (khoảng 1% thang 16 bit) coi như im lặng.
SILENCE_LEVEL = 330
# Cắt rộng ra hai bên một chút để không mất âm cuối câu.
CUT_MARGIN_SEC = 0.04
MIN_CLIP_SEC = 0.1


class Sound(NamedTuple):
    """Âm thanh PCM 16 bit, một kênh."""

    samples: array
    rate: int


def _read_wav(data: bytes) -> Sound | None:
    """None nếu không phải WAV 16 bit một kênh."""
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() <= 0:
                return None
            raw = wav.readframes(wav.getnframes())
            return Sound(array("h", raw[: len(raw) // 2 * 2]), wav.getframerate())
    except (wave.Error, EOFError):
        return None


def _write_wav(sound: Sound) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sound.rate)
        wav.writeframes(sound.samples.tobytes())
    return buffer.getvalue()


def cut_sentences(data: bytes, captions: Sequence[Caption] | None, count: int) -> list[bytes] | None:
    """Cắt âm thanh thành đúng `count` câu theo mốc. Mốc thiếu hoặc không khớp thì trả None."""
    if not captions or len(captions) != count:
        return None
    sound = _read_wav(data)
    if sound is None:
        return None
    total = len(sound.samples) / sound.rate
    pieces: list[bytes] = []
    for index, caption in enumerate(captions):
        # Phần nới ra không lấn quá nửa khoảng nghỉ, để không dính tiếng của câu bên cạnh.
        before = captions[index - 1].end if index else 0.0
        after = captions[index + 1].start if index + 1 < count else total
        start = caption.start - min(CUT_MARGIN_SEC, max(0.0, caption.start - before) / 2)
        end = caption.end + min(CUT_MARGIN_SEC, max(0.0, after - caption.end) / 2)
        if end > total + CUT_MARGIN_SEC or end - start < MIN_CLIP_SEC:
            return None
        samples = sound.samples[round(start * sound.rate) : round(end * sound.rate)]
        pieces.append(_write_wav(Sound(samples, sound.rate)))
    return pieces


def _edge_silence(samples: Sequence[int], limit: int) -> int:
    """Số mẫu im lặng ở đầu dãy, đếm tối đa `limit` mẫu."""
    for index, sample in enumerate(samples[:limit]):
        if abs(sample) > SILENCE_LEVEL:
            return index
    return min(limit, len(samples))


async def _as_sound(data: bytes, rate: int) -> Sound:
    sound = _read_wav(data)
    if sound is not None and sound.rate == rate:
        return sound
    raw = await run_ffmpeg(
        *("-v", "error", "-i", "pipe:0"),
        *("-f", "s16le", "-ac", "1", "-ar", str(rate), "pipe:1"),
        stdin=data,
    )
    return Sound(array("h", raw), rate)


async def join_sentences(
    clips: Sequence[bytes], *, pause_sec: float
) -> tuple[bytes, list[tuple[float, float]]]:
    """Nối các câu thành một WAV, trả kèm mốc (đầu, cuối) từng câu.

    Khoảng im lặng có sẵn ở hai đầu câu được tính vào `pause_sec`, nên chỗ nối không dài thêm.
    """
    rate = next(
        (sound.rate for clip in clips if (sound := _read_wav(clip)) is not None),
        DEFAULT_SAMPLE_RATE,
    )
    pause = round(pause_sec * rate)
    joined = array("h")
    spans: list[tuple[float, float]] = []
    for clip in clips:
        samples = (await _as_sound(clip, rate)).samples
        if joined:
            silence = _edge_silence(joined[: -pause - 1 : -1], pause) + _edge_silence(samples, pause)
            joined.extend(array("h", bytes(2 * max(0, pause - silence))))
        start = len(joined)
        joined.extend(samples)
        spans.append((start / rate, len(joined) / rate))
    return _write_wav(Sound(joined, rate)), spans
