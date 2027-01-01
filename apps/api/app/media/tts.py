import base64
import io
import math
import struct
import wave
from collections.abc import Callable, Sequence
from typing import NamedTuple

import httpx

from app.core.config import settings
from app.core.vast import VastClient
from app.media.captions import pair_captions, sentences_for_tts
from app.media.ffmpeg import run_ffmpeg
from app.media.slide_spec import Caption
from app.media.tts_normalizer import normalize_for_tts


class Speech(NamedTuple):
    data: bytes
    ext: str
    captions: list[Caption] | None = None


async def audio_duration_sec(audio: bytes) -> float:
    """Độ dài thật của lời đọc. Không đọc được thì ném lỗi: đoán thiếu là video cắt mất lời."""
    try:
        with wave.open(io.BytesIO(audio), "rb") as wav:
            # Đếm dữ liệu có thật, vì WAV gửi theo luồng ghi sai độ dài ở đầu file.
            frames = wav.readframes(wav.getnframes())
            if frames:
                return len(frames) / (wav.getframerate() * wav.getnchannels() * wav.getsampwidth())
    except (wave.Error, EOFError):
        pass  # không phải WAV PCM, ví dụ mp3
    except ZeroDivisionError as error:
        raise RuntimeError("Cannot read narration audio: WAV sample rate is 0") from error
    return await _decoded_duration_sec(audio)


async def _decoded_duration_sec(audio: bytes) -> float:
    """Giải mã hết rồi đếm mẫu. ffprobe nhanh hơn nhưng chỉ ước lượng với mp3 thiếu mục lục."""
    sample_rate = 8000
    try:
        pcm = await run_ffmpeg(
            *("-v", "error", "-i", "pipe:0"),
            *("-f", "s16le", "-ac", "1", "-ar", str(sample_rate), "pipe:1"),
            stdin=audio,
        )
    except RuntimeError as error:
        raise RuntimeError(f"Cannot read narration audio: {error}") from error
    if not pcm:
        raise RuntimeError("Cannot read narration audio: no sound")
    return len(pcm) / (2 * sample_rate)  # mỗi mẫu 2 byte


async def _flac_to_wav(flac: bytes, sample_rate: int) -> bytes:
    """FLAC chỉ để tải về cho nhanh. Các bước sau cắt, nối từng câu trên WAV."""
    pcm = await run_ffmpeg(
        *("-v", "error", "-i", "pipe:0"),
        *("-f", "s16le", "-ac", "1", "-ar", str(sample_rate), "pipe:1"),
        stdin=flac,
    )
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm)
    return buf.getvalue()


class TTSService:
    async def synthesize(
        self,
        *,
        text: str,
        voice: str | None = None,
        language: str = "vi",
        speech_rate: float = 1.0,
        fallback_duration_sec: float = 4.0,
        rewrite: Callable[[str], str] | None = None,
        sentences: Sequence[str] | None = None,
    ) -> Speech:
        """Đọc `text`. Có `sentences` thì đọc đúng các câu đó, không tách lại từ `text`."""
        rate = max(0.75, min(1.35, speech_rate))
        if sentences is None:
            pairs = sentences_for_tts(text, language, rewrite=rewrite)
        else:
            spoken_sentences = [normalize_for_tts(raw, language) for raw in sentences]
            if rewrite is not None:
                spoken_sentences = [rewrite(spoken) for spoken in spoken_sentences]
            pairs = list(zip(sentences, spoken_sentences, strict=True))
        if settings.TTS_MOCK_MODE:
            duration = max(2.0, min(12.0, fallback_duration_sec / rate))
            return self._mock_speech([raw for raw, _ in pairs], duration)

        chosen_voice = voice or settings.TTS_DEFAULT_VOICE
        spoken_text = " ".join(spoken for _, spoken in pairs)
        if settings.TTS_PROVIDER == "vast":
            return await self._via_vast(
                text=spoken_text,
                sentences=pairs,
                voice=chosen_voice,
                language=language,
                speech_rate=rate,
            )

        return await self._via_openai_http(
            text=spoken_text, voice=chosen_voice, language=language, speech_rate=rate
        )

    async def _via_vast(
        self,
        *,
        text: str,
        sentences: list[tuple[str, str]] | None = None,
        voice: str,
        language: str,
        speech_rate: float,
    ) -> Speech:
        client = VastClient("tts", settings.VAST_API_KEY)
        payload: dict[str, object] = {
            "text": text,
            "voice": voice,
            "language": language,
            "speed": speech_rate,
            "format": "flac",
        }
        if sentences:
            payload["sentences"] = [spoken for _, spoken in sentences]
        output = await client.run_and_wait(payload)
        ext = str(output.get("format", "wav")).lower()
        captions = (
            pair_captions([raw for raw, _ in sentences], output["segments"])
            if sentences and "segments" in output
            else None
        )
        if output.get("audio_base64"):
            audio = base64.b64decode(output["audio_base64"])
            if ext == "flac":  # worker bản cũ vẫn trả wav
                audio, ext = await _flac_to_wav(audio, int(output["sample_rate"])), "wav"
            return Speech(audio, ext, captions)
        raise ValueError(f"Unexpected TTS payload keys: {list(output.keys())}")

    async def _via_openai_http(
        self,
        *,
        text: str,
        voice: str,
        language: str,
        speech_rate: float,
    ) -> Speech:
        headers = {"Content-Type": "application/json"}
        if settings.TTS_API_KEY:
            headers["Authorization"] = f"Bearer {settings.TTS_API_KEY}"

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
            return Speech(resp.content, ext)

    def _mock_speech(self, sentences: list[str], duration_sec: float) -> Speech:
        """Tiếng giả lập. Nhiều câu thì chia thời gian theo độ dài chữ, có mốc như giọng thật."""
        data = self._build_mock_wav(duration_sec=duration_sec)
        if len(sentences) < 2:
            return Speech(data, "wav")
        total = sum(len(sentence) for sentence in sentences)
        captions: list[Caption] = []
        start = 0.0
        for sentence in sentences:
            end = min(duration_sec, start + duration_sec * len(sentence) / total)
            captions.append(Caption(text=sentence, start=start, end=end))
            start = end
        return Speech(data, "wav", captions)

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
