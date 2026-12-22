"""Chuẩn hóa lời đọc trước khi đưa sang TTS, để giọng đọc không vấp ở ký hiệu và Markdown."""


# TODO(PR-PIPE-06): Xóa dấu Markdown (**, __, `, #) và đổi ký hiệu (%, >=, <=, !=, ->, ^2) thành
# chữ tiếng Việt khi language là "vi". Giữ nguyên gạch nối như "self-attention", "Toán - Lý".
def normalize_for_tts(text: str, language: str = "vi") -> str:
    """Trả về câu đã sẵn sàng để đọc."""
    raise NotImplementedError("PR-PIPE-06")
