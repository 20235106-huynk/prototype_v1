import base64
import io
import math
import struct
import wave

import httpx

from app.core.config import settings
from app.core.runpod import RunpodQueueClient
from app.media.tts_normalizer import normalize_for_tts


def wav_duration_sec(audio_bytes: bytes, ext: str, fallback: float) -> float:
    """Đo độ dài thật của file WAV, để khung hình video khớp với giọng đọc."""
    if ext == "wav":
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                rate = wf.getframerate()
                if rate > 0:
                    return round(wf.getnframes() / float(rate), 2)
        except Exception:
            pass
    return fallback


class TTSService:
    async def synthesize(
        self,
        *,
        text: str,
        voice: str | None = None,
        language: str = "vi",
        speech_rate: float = 1.0,
        fallback_duration_sec: float = 4.0,
    ) -> tuple[bytes, str]:
        text = normalize_for_tts(text, language)
        rate = max(0.75, min(1.35, speech_rate))
        if settings.TTS_MOCK_MODE:
            duration = max(2.0, min(12.0, fallback_duration_sec / rate))
            return self._build_mock_wav(duration_sec=duration), "wav"

        chosen_voice = voice or settings.TTS_DEFAULT_VOICE
        if settings.TTS_PROVIDER == "runpod_queue":
            return await self._via_runpod_queue(
                text=text, voice=chosen_voice, language=language, speech_rate=rate
            )

        return await self._via_openai_http(
            text=text, voice=chosen_voice, language=language, speech_rate=rate
        )

    async def _via_runpod_queue(
        self,
        *,
        text: str,
        voice: str,
        language: str,
        speech_rate: float,
    ) -> tuple[bytes, str]:
        client = RunpodQueueClient(
            endpoint_base_url=settings.TTS_BASE_URL,
            api_key=settings.effective_tts_api_key,
        )
        output = await client.run_and_wait(
            {
                "text": text,
                "voice": voice,
                "language": language,
                "speed": speech_rate,
                "format": "wav",
            }
        )
        # TODO(PR-AI-04): Lấy thêm captions (mốc thời gian phụ đề) do worker trả về, nếu có.
        ext = str(output.get("format", "wav")).lower()
        if output.get("audio_base64"):
            return base64.b64decode(output["audio_base64"]), ext
        if output.get("audio_url"):
            async with httpx.AsyncClient(timeout=60.0) as http:
                resp = await http.get(output["audio_url"])
                resp.raise_for_status()
                return resp.content, ext
        raise ValueError(f"Unexpected Runpod TTS payload keys: {list(output.keys())}")

    async def _via_openai_http(
        self,
        *,
        text: str,
        voice: str,
        language: str,
        speech_rate: float,
    ) -> tuple[bytes, str]:
        headers = {"Content-Type": "application/json"}
        if settings.effective_tts_api_key:
            headers["Authorization"] = f"Bearer {settings.effective_tts_api_key}"

        url = f"{settings.TTS_BASE_URL.rstrip('/')}/v1/audio/speech"
        payload = {
            "model": "tts-1",
            "input": text,
            "voice": voice,
            "language": language,
            "speed": speech_rate,
            "response_format": "wav",
        }
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "")
            ext = "mp3" if "mpeg" in content_type or "mp3" in content_type else "wav"
            return resp.content, ext

    @staticmethod
    def _build_mock_wav(duration_sec: float = 4.0, sample_rate: int = 22050) -> bytes:
        """Produces a valid PCM WAV with a short soft chime at the start for local testing."""
        num_samples = int(duration_sec * sample_rate)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            frames = bytearray()
            for i in range(num_samples):
                if i < int(0.2 * sample_rate):
                    t = i / sample_rate
                    sample = int(2000 * math.sin(2 * math.pi * 440 * t) * (1 - t / 0.2))
                else:
                    sample = 0
                frames.extend(struct.pack("<h", sample))
            wf.writeframes(bytes(frames))
        return buf.getvalue()
