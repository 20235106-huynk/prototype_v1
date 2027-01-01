"""Thử image khi build: trọng số có sẵn trong image nên đọc thử được bằng CPU, không cần mạng."""

import base64

import torch
from handler import handler

assert torch.__version__ == "2.8.0+cu128", torch.__version__

out = handler({"text": "Xin chào các em.", "speed": 1.2})
assert out.get("sample_rate") == 48000 and "segments" not in out, out.get("error")

sentences = ["Hôm nay chúng ta học về quang hợp.", "Cây xanh cần ánh sáng mặt trời."]
first, second = handler({"sentences": sentences, "speed": 1.2})["segments"]
# Câu trước tự lặng đủ lâu ở cuối thì không chèn thêm khoảng nghỉ, nên hai mốc có thể bằng nhau.
assert 0 <= first["start"] < first["end"] <= second["start"] < second["end"], (first, second)
flac = handler({"text": "Xin chào các em.", "format": "flac"})
assert flac["format"] == "flac" and base64.b64decode(flac["audio_base64"]).startswith(b"fLaC")
print("TTS worker OK")
