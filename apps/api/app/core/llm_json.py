"""Lấy phần JSON trong câu trả lời của LLM."""

import json
import re


def extract_json(text: str) -> str:
    """Bỏ phần suy nghĩ và khung ``` quanh JSON. Không kiểm tra JSON có đúng hay không."""
    text = text.strip()
    # Đã là JSON thì giữ nguyên: "</think>" nằm trong đó là nội dung bài, không phải thẻ.
    if text.startswith("{"):
        try:
            json.loads(text)
            return text
        except json.JSONDecodeError:
            pass
    # Có model chỉ trả thẻ đóng, vì thẻ mở đã nằm sẵn trong prompt.
    text = text.rpartition("</think>")[2].strip()
    if text.startswith("{"):  # khung ``` nằm sau đó là nội dung bài
        return text
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    return fence.group(1) if fence else text
