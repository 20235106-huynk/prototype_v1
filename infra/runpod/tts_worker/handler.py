import base64
import io
import subprocess
import wave
from typing import Any

import numpy as np
import runpod
from vieneu import Vieneu

# Nạp ở cấp module để model nằm sẵn trong VRAM giữa các job.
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


def _synthesize_pcm(text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
    """Trả về (sóng âm mono float32, sample_rate)."""
    # SDK tự chia câu dài rồi nối lại, nghỉ dài ngắn theo dấu câu.
    waveform = np.asarray(TTS.infer(text, voice=voice), dtype=np.float32).reshape(-1)
    if waveform.size == 0:
        return waveform, TTS.sample_rate
    waveform = _change_speed(waveform, TTS.sample_rate, speed)
    peak = float(np.abs(waveform).max())
    if peak > PEAK_LIMIT:
        waveform = waveform * (PEAK_LIMIT / peak)
    return waveform, TTS.sample_rate


def _pcm_to_wav_bytes(waveform: np.ndarray, sample_rate: int) -> bytes:
    pcm16 = np.clip(waveform * 32767.0, -32768, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()


def handler(job: dict[str, Any]) -> dict[str, Any]:
    inp = job.get("input", {})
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

    waveform, sr = _synthesize_pcm(text=text, voice=voice, speed=speed)
    if waveform.size == 0:
        return {"error": "The text has nothing to read aloud."}
    # TODO(PR-AI-04): Căn mốc thời gian (WhisperX) trên waveform, trả thêm captions
    # gồm các cụm 8–14 từ.
    wav_bytes = _pcm_to_wav_bytes(waveform, sr)
    return {
        "audio_base64": base64.b64encode(wav_bytes).decode("ascii"),
        "format": "wav",
        "sample_rate": sr,
    }


if __name__ == "__main__":
    runpod.serverless.start({"handler": handler})
