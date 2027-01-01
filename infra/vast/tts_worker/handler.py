import base64
import io
import math
import subprocess
import wave
from typing import Any

import numpy as np
from vieneu import Vieneu
from vieneu_utils.core_utils import pause_pad_samples

# Nạp ở cấp module để model nằm sẵn trong VRAM giữa các việc.
# Image chỉ đóng sẵn trọng số PyTorch, nên không để SDK tự chuyển sang ONNX khi thiếu GPU.
TTS = Vieneu(backend="pytorch")

# Mã giọng của ứng dụng -> giọng dựng sẵn của VieNeu.
VOICES = {
    "vi-female-1": "Ngọc Huyền",
    "vi-male-1": "Minh Quân",
    "vi-female-2": "Thùy Dung",
    "en-female-1": "Mai Anh",
}
MIN_SPEED, MAX_SPEED = 0.75, 1.5
PEAK_LIMIT = 0.95
# Đoạn đọc thử lúc khởi động, dài cỡ lời giảng của một slide.
SAMPLE = {
    "sentences": [
        "Hôm nay chúng ta học về quang hợp.",
        "Cây xanh dùng ánh sáng mặt trời để tạo ra chất hữu cơ từ nước và khí các-bô-níc.",
        "Nhờ đó cây lớn lên và thải ra khí ô-xy cho chúng ta thở.",
    ]
}


def _change_speed(waveform: np.ndarray, sample_rate: int, speed: float) -> np.ndarray:
    """Đổi tốc độ đọc mà giữ nguyên cao độ. VieNeu không có tham số tốc độ."""
    if abs(speed - 1.0) < 0.01:
        return waveform
    raw = ["-f", "f32le", "-ar", str(sample_rate), "-ac", "1"]
    result = subprocess.run(
        ["ffmpeg", "-v", "error", *raw, "-i", "pipe:0", "-af", f"atempo={speed}", *raw, "pipe:1"],
        input=waveform.astype("<f4").tobytes(),
        capture_output=True,
        check=True,
    )
    return np.frombuffer(result.stdout, dtype="<f4")


def _finalize_waveform(waveform: np.ndarray, sample_rate: int, speed: float) -> np.ndarray:
    """Áp dụng tốc độ đọc và giới hạn đỉnh cho toàn bộ sóng âm."""
    if waveform.size == 0:
        return waveform
    waveform = _change_speed(waveform, sample_rate, speed)
    peak = float(np.abs(waveform).max())
    if peak > PEAK_LIMIT:
        waveform = waveform * (PEAK_LIMIT / peak)
    return waveform


def _synthesize_pcm(text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
    """Trả về (sóng âm mono float32, sample_rate)."""
    # SDK tự chia câu dài rồi nối lại, nghỉ dài ngắn theo dấu câu.
    waveform = np.asarray(TTS.infer(text, voice=voice), dtype=np.float32).reshape(-1)
    return _finalize_waveform(waveform, TTS.sample_rate, speed), TTS.sample_rate


def _synthesize_sentences_pcm(
    sentences: list[str], voice: str, speed: float
) -> tuple[np.ndarray, int, list[dict[str, float]]]:
    """Đọc từng câu theo lô, nối khoảng nghỉ và trả kèm mốc thời gian từng câu."""
    sr = TTS.sample_rate
    raw_waves = TTS.infer_batch(sentences, voice=voice)
    chunks: list[np.ndarray] = []
    sample_spans: list[tuple[int, int]] = []
    last_voiced: np.ndarray | None = None
    cursor = 0

    for raw_wave in raw_waves:
        chunk = np.asarray(raw_wave, dtype=np.float32).reshape(-1)
        if chunk.size == 0:
            sample_spans.append((cursor, cursor))
            continue
        if last_voiced is not None:
            pad = int(pause_pad_samples(last_voiced, chunk, sr, 0.5))
            if pad > 0:
                chunks.append(np.zeros(pad, dtype=np.float32))
                cursor += pad
        start = cursor
        chunks.append(chunk)
        cursor += chunk.size
        sample_spans.append((start, cursor))
        last_voiced = chunk

    if not chunks:
        return np.empty(0, dtype=np.float32), sr, []

    waveform = np.concatenate(chunks)
    before_samples = waveform.size
    waveform = _finalize_waveform(waveform, sr, speed)
    if waveform.size == 0:
        return waveform, sr, []

    scale = waveform.size / before_samples
    max_sec = math.floor((waveform.size / sr) * 1000) / 1000
    segments = [
        {
            "start": min(round(start * scale / sr, 3), max_sec),
            "end": min(round(end * scale / sr, 3), max_sec),
        }
        for start, end in sample_spans
    ]
    return waveform, sr, segments


def _pcm_to_wav_bytes(waveform: np.ndarray, sample_rate: int) -> bytes:
    pcm16 = np.clip(waveform * 32767.0, -32768, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()


def _wav_to_flac(wav_bytes: bytes) -> bytes:
    """Nén không mất chất lượng, còn khoảng một phần ba, để gửi về nhanh hơn."""
    command = ["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "flac", "pipe:1"]
    return subprocess.run(command, input=wav_bytes, capture_output=True, check=True).stdout


def handler(inp: dict[str, Any]) -> dict[str, Any]:
    sentences = inp.get("sentences")
    if sentences is not None:
        if (
            not isinstance(sentences, list)
            or not sentences
            or not all(isinstance(s, str) for s in sentences)
        ):
            return {"error": "'sentences' must be a non-empty list of strings."}
        text = ""
    else:
        text = str(inp.get("text", "")).strip()
        if not text:
            return {"error": "Missing 'text' in input."}

    voice_code = str(inp.get("voice", "vi-female-1"))
    voice = VOICES.get(voice_code)
    if voice is None:
        return {"error": f"Unknown voice '{voice_code}'. Available: {', '.join(VOICES)}."}

    try:
        speed = float(inp.get("speed", 1.0))
    except (TypeError, ValueError):
        return {"error": "'speed' must be a number."}
    if not MIN_SPEED <= speed <= MAX_SPEED:
        return {"error": f"'speed' must be between {MIN_SPEED} and {MAX_SPEED}."}

    if sentences is not None:
        waveform, sr, segments = _synthesize_sentences_pcm(
            sentences=sentences, voice=voice, speed=speed
        )
    else:
        waveform, sr = _synthesize_pcm(text=text, voice=voice, speed=speed)
        segments = None

    if waveform.size == 0:
        return {"error": "The text has nothing to read aloud."}

    audio, audio_format = _pcm_to_wav_bytes(waveform, sr), "wav"
    if inp.get("format") == "flac":
        audio, audio_format = _wav_to_flac(audio), "flac"
    result: dict[str, Any] = {
        "audio_base64": base64.b64encode(audio).decode("ascii"),
        "format": audio_format,
        "sample_rate": sr,
    }
    if segments is not None:
        result["segments"] = segments
    return result


if __name__ == "__main__":
    from server import serve

    serve(lambda: handler, sample=SAMPLE, port=3001)
