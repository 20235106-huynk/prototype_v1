"""Lấy JSON trong câu trả lời của LLM, dùng chung cho mọi chỗ gọi."""

from types import SimpleNamespace
from typing import Any

import pytest

from app.core.llm_json import extract_json
from app.domains.materials.indexer import MaterialIndexer


@pytest.mark.parametrize(
    "text",
    [
        '{"a": 1}',
        '<think>nghĩ {"a": 2}</think>{"a": 1}',
        'nghĩ, thẻ mở nằm trong prompt</think>\n{"a": 1}',
        '<think>x</think>\n```json\n{"a": 1}\n```',
        '```\n{"a": 1}\n```',
    ],
)
def test_extract_json(text: str):
    assert extract_json(text) == '{"a": 1}'


@pytest.mark.parametrize("answer", ['{"code": "</think>"}', '{"code": "```json\\n{}\\n```"}'])
def test_extract_json_keeps_markers_inside_values(answer: str):
    assert extract_json(answer) == answer


def test_extract_json_keeps_code_block_in_a_value_after_thinking():
    answer = '{"code": "```json\\n{}\\n```"}'
    assert extract_json(f"<think>nghĩ</think>\n{answer}") == answer


async def test_section_summary_ignores_thinking():
    async def create(**_options: Any) -> Any:
        content = 'nghĩ một lúc</think>{"summary": "Tóm tắt của AI", "key_concepts": ["lá"]}'
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    indexer = MaterialIndexer()
    indexer._llm_client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )

    summary = await indexer._summarize_section(heading="Quang hợp", content="Lá cây. " * 30)

    assert summary == ("Tóm tắt của AI", ["lá"])
