"""Kiểm tra bước dọn lời đọc trước khi gửi sang TTS."""

import pytest

from app.core.config import settings
from app.media import TTSService
from app.media.tts import Speech
from app.media.tts_normalizer import normalize_for_tts


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Toán
        ("Nếu x >= 5 và y<=3 thì dừng.", "Nếu x ≥ 5 và y≤3 thì dừng."),
        ("Với a != b và x!=0.", "Với a ≠ b và x≠0."),
        ("Ta có 5!=120 và n! = 1.", "Ta có 5!=120 và n! = 1."),
        ("A <=> B, A => B, A -> B", "A ⇔ B, A ⇒ B, A -> B"),
        ("ax² + bx + c = 0", "ax² + bx + c = 0"),
        ("Tích 2**3 và 4 ** 2 ** 1", "Tích 2**3 và 4 ** 2 ** 1"),
        # Vật lý, Hóa học
        ("Gia tốc 9,8 m/s², diện tích 25 m².", "Gia tốc 9,8 m/s², diện tích 25 m²."),
        ("2H₂ + O₂ → 2H₂O", "2H₂ + O₂ → 2H₂O"),
        # CNTT
        ("Gọi `print(x)` trong C# và C++.", "Gọi print(x) trong C# và C++."),
        ("Biến snake_case và a__b__c", "Biến snake_case và a__b__c"),
        (
            "Cơ chế **self-attention** có độ phức tạp O(n^2).",
            "Cơ chế self-attention có độ phức tạp O(n^2).",
        ),
        # Kinh tế
        ("Lãi suất **tăng 20%** và __giảm__ 0.5%.", "Lãi suất tăng 20% và giảm 0.5%."),
        ("Từ 10-20% dân số.", "Từ 10-20% dân số."),
        # Gạch nối và tiêu đề
        ("Học e-learning môn Toán - Lý.", "Học e-learning môn Toán - Lý."),
        ("## Mở bài\nChào các em.\n# Kết bài", "Mở bài\nChào các em.\nKết bài"),
        ("**Một** và **hai**, (**ba**).", "Một và hai, (ba)."),
        ("", ""),
    ],
)
def test_normalize_vietnamese(text, expected):
    assert normalize_for_tts(text) == expected
    assert normalize_for_tts(expected) == expected


def test_other_languages_only_lose_markdown():
    assert normalize_for_tts("**Stop** if x >= 5", "en") == "Stop if x >= 5"


@pytest.mark.parametrize(
    ("provider", "method"),
    [("runpod_queue", "_via_runpod_queue"), ("openai_http", "_via_openai_http")],
)
async def test_synthesize_sends_normalized_text(monkeypatch, provider, method):
    sent = {}

    async def fake_send(self, **kwargs):
        sent.update(kwargs)
        return Speech(b"audio", "wav")

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", provider)
    monkeypatch.setattr(TTSService, method, fake_send)

    await TTSService().synthesize(text="**Dừng** khi x >= 5")

    assert sent["text"] == "Dừng khi x ≥ 5"
