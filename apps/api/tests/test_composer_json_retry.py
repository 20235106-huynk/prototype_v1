"""Đọc JSON của LLM và xin sửa đúng một lần (PR-PIPE-04). LLM ở đây là client giả."""

import asyncio
import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from openai import APIConnectionError
from openai.resources.chat.completions import AsyncCompletions
from pydantic import ValidationError

from app.core.config import settings
from app.core.temporary_errors import is_temporary
from app.domains.auth.models import User
from app.domains.lectures.composer import (
    ChapterSlidesDraft,
    CriticReview,
    CurriculumBlueprint,
    LectureComposer,
)
from app.domains.lectures.models import Lecture, LectureJobStatus
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS
from app.workers import common
from app.workers.runs import outline as outline_worker
from tests.test_cancel_run import (  # noqa: F401 (events, sessions là fixture)
    Events,
    Sessions,
    _cancel_directly,
    _lecture,
    _start,
    _state,
    events,
    sessions,
)

GOOD = '{"approved": true, "score": 9}'
MISSING_SCORE = '<think>Chắc là {"score": 1}</think>\n```json\n{"approved": true}\n```'


def _reply(content: str | None) -> SimpleNamespace:
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def _fake_llm(monkeypatch: pytest.MonkeyPatch, *replies: str | None) -> list[dict[str, Any]]:
    """Trả lần lượt từng câu; ghi lại tham số của mỗi lượt gọi."""
    calls: list[dict[str, Any]] = []
    left = list(replies)

    async def create(_: AsyncCompletions, **kwargs: Any) -> Any:
        calls.append(kwargs | {"messages": list(kwargs["messages"])})
        return _reply(left.pop(0))

    monkeypatch.setattr(AsyncCompletions, "create", create)
    return calls


async def _review(composer: LectureComposer | None = None) -> CriticReview:
    return await (composer or LectureComposer())._call_structured_llm(
        CriticReview, system_prompt="Hệ thống", user_prompt="Đề bài", temperature=0.7
    )


async def test_missing_field_is_fixed_by_one_more_call(monkeypatch: pytest.MonkeyPatch):
    calls = _fake_llm(monkeypatch, MISSING_SCORE, f"<think>Sửa</think>{GOOD}")

    review = await _review()

    assert (review.approved, review.score) == (True, 9)
    assert [call["temperature"] for call in calls] == [0.7, 0.0]
    assert {call["response_format"]["type"] for call in calls} == {"json_object"}
    assert calls[1]["messages"][:2] == calls[0]["messages"]
    answer, request = calls[1]["messages"][2:]
    assert answer == {"role": "assistant", "content": '{"approved": true}'}
    assert request["role"] == "user" and "- score: Field required" in request["content"]


async def test_good_answer_is_not_sent_again(monkeypatch: pytest.MonkeyPatch):
    calls = _fake_llm(monkeypatch, GOOD)
    await _review()
    assert len(calls) == 1


@pytest.mark.parametrize("bad", ['{"approved": true', "không phải JSON", None])
async def test_gives_up_after_one_fix(monkeypatch: pytest.MonkeyPatch, bad: str | None):
    calls = _fake_llm(monkeypatch, bad, bad, GOOD)

    with pytest.raises(ValidationError):
        await _review()

    assert len(calls) == 2
    assert all(message["content"] for message in calls[1]["messages"])


async def test_lost_connection_while_fixing_is_temporary(monkeypatch: pytest.MonkeyPatch):
    """Composer ném lại lỗi JSON, nhưng lần chạy vẫn phải được tự chạy lại."""
    answers = [_reply(MISSING_SCORE)]

    async def create(_: AsyncCompletions, **kwargs: Any) -> Any:
        if answers:
            return answers.pop()
        raise APIConnectionError(request=httpx.Request("POST", "http://llm"))

    monkeypatch.setattr(AsyncCompletions, "create", create)

    with pytest.raises(ValidationError) as error:
        await _review()
    assert is_temporary(error.value)


async def test_fix_request_stays_short(monkeypatch: pytest.MonkeyPatch):
    bad = json.dumps({"approved": True, "score": 9, "issues": [1] * 50})
    calls = _fake_llm(monkeypatch, bad, GOOD)
    await _review()
    assert calls[1]["messages"][-1]["content"].count("- issues.") == 10


async def test_json_schema_mode_sends_the_schema(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "LLM_STRUCTURED_OUTPUT_MODE", "json_schema")
    calls = _fake_llm(monkeypatch, '{"slides": []}')

    await LectureComposer()._call_structured_llm(
        ChapterSlidesDraft, system_prompt="", user_prompt="", temperature=0
    )

    sent = calls[0]["response_format"]
    assert sent["type"] == "json_schema"
    assert (sent["json_schema"]["name"], sent["json_schema"]["strict"]) == (
        "ChapterSlidesDraft",
        True,
    )
    # Thiếu `figure` ở đây thì máy chủ cấm AI chọn hình; schema trong prompt vẫn không có.
    in_prompt = ChapterSlidesDraft.model_json_schema()
    assert "figure" in sent["json_schema"]["schema"]["$defs"]["SlideDraft"]["properties"]
    assert "figure" not in in_prompt["$defs"]["SlideDraft"]["properties"]


@pytest.mark.parametrize(("effort", "sent"), [("", {}), ("low", {"reasoning_effort": "low"})])
async def test_reasoning_effort_is_sent_only_when_set(
    monkeypatch: pytest.MonkeyPatch, effort: str, sent: dict[str, str]
):
    monkeypatch.setattr(settings, "LLM_REASONING_EFFORT", effort)
    calls = _fake_llm(monkeypatch, GOOD)
    await _review()
    assert {k: v for k, v in calls[0].items() if k == "reasoning_effort"} == sent
    assert calls[0]["max_tokens"] == settings.LLM_MAX_OUTPUT_TOKENS


async def test_outline_is_fixed_too(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
    chapter = {"chapter_index": 1, "chapter_title": "Mở đầu", "learning_goal": "Biết"}
    good = {"deck_title": "Bài", "chapters": [chapter]}
    replies = [json.dumps(good | {"chapters": []}), json.dumps(good)]

    async def create(_: AsyncCompletions, **kwargs: Any) -> Any:
        if not kwargs.get("stream"):
            return _reply(replies.pop(0))

        async def chunks():
            yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Ý"))])

        return chunks()

    async def ignore(event: str, data: dict) -> None: ...

    monkeypatch.setattr(AsyncCompletions, "create", create)

    plan, blueprint = await LectureComposer()._plan_curriculum(
        document_map="",
        section_codes=[],
        lecture=Lecture(title="Bài", language="vi", duration_minutes=45, objectives=[]),
        pack=BUILTIN_SUBJECT_PACKS["general"],
        structure=[],
        target_slide_count=None,
        on_event=ignore,
    )

    assert (plan, blueprint) == ("Ý", CurriculumBlueprint.model_validate(good))
    assert replies == []


async def test_cancelled_run_stops_the_fix(
    sessions: Sessions,  # noqa: F811
    committed_user: User,
    events: Events,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(common, "HEARTBEAT_SEC", 0.05)
    job = await _start(sessions, await _lecture(sessions, committed_user))
    calls: list[str] = []

    async def create(_: AsyncCompletions, **kwargs: Any) -> Any:
        calls.append("start")
        if len(calls) == 1:
            return _reply(MISSING_SCORE)
        await _cancel_directly(sessions, job)
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            calls.append("aborted")
            raise

    async def propose(self: LectureComposer, **kwargs: Any) -> Any:
        await _review(self)
        raise AssertionError("Lần chạy phải dừng trong lúc xin sửa")

    monkeypatch.setattr(AsyncCompletions, "create", create)
    monkeypatch.setattr(LectureComposer, "propose_outline", propose)

    async with asyncio.timeout(5):
        assert await outline_worker.run_outline({}, str(job.id)) == "stopped"

    assert calls == ["start", "start", "aborted"]
    assert await _state(sessions, job) == (LectureJobStatus.CANCELLED, 20, [-10])
