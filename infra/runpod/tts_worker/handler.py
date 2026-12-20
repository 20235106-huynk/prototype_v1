import base64
import io
import os
import wave
from typing import Any

import numpy as np
import runpod

# Default example uses Kokoro/pluggable TTS interface.
# Swap `_synthesize_pcm` with your preferred Vietnamese TTS engine (e.g. F5-TTS, VieNeu-TTS, XTTS).
TTS_ENGINE = os.getenv("TTS_ENGINE", "kokoro")
SAMPLE_RATE = int(os.getenv("TTS_SAMPLE_RATE", "24000"))


def _synthesize_pcm(text: str, voice: str, language: str) -> tuple[np.ndarray, int]:
    """
    Replace this function body with your chosen Vietnamese TTS model inference
    (loaded at module level outside `handler` to keep VRAM warm across jobs).
    Returns (float32_mono_waveform, sample_rate).
    """
    duration_sec = max(2.0, min(60.0, len(text) / 14.0))
    samples = np.zeros(int(duration_sec * SAMPLE_RATE), dtype=np.float32)
    return samples, SAMPLE_RATE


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

    voice = str(inp.get("voice", "vi-female-1"))
    language = str(inp.get("language", "vi"))

    waveform, sr = _synthesize_pcm(text=text, voice=voice, language=language)
    wav_bytes = _pcm_to_wav_bytes(waveform, sr)
    return {
        "audio_base64": base64.b64encode(wav_bytes).decode("ascii"),
        "format": "wav",
        "sample_rate": sr,
    }


if __name__ == "__main__":
    runpod.serverless.start({"handler": handler})
