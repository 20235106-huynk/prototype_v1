"""scripts/verify_live_llm.py: các phép đo phải đúng trước khi trả tiền GPU để chạy nó."""

import json
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import TypeAdapter
from sqlalchemy import func, select
from typer.testing import CliRunner

from app.core.config import settings
from app.domains.auth.models import User
from app.domains.lectures.models import Lecture
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial, MaterialSection
from app.media.figures import Figure
from app.media.slide_spec import SlideSpec
from scripts import verify_live_llm as live


def _slide(number: int, **figure: Any) -> SlideSpec:
    return SlideSpec(slide_number=number, title=f"Slide {number}", figure=figure or None)


# --- Bài mẫu -------------------------------------------------------------------------------------


def test_samples_are_usable():
    samples = live.load_samples()

    assert [s.name for s in samples] == ["hoa", "ly", "toan"]
    for sample in samples:
        assert len(sample.sections) == 3
        for figure in sample.expected_figures:
            TypeAdapter(Figure).validate_python(figure)
    assert [s.name for s in live.load_samples(["toan"])] == ["toan"]
    with pytest.raises(ValueError, match="hoa"):
        live.load_samples(["sinh"])


# --- Trích nguồn ---------------------------------------------------------------------------------


def test_citations_are_read_from_raw_answers():
    first = {
        "slides": [
            {"title": "A", "source_section_ids": ["[sec_01]", " sec_02 ", "sec_09"]},
            {"title": "B"},
        ]
    }
    second = {"slides": [{"title": "C", "source_section_ids": ["sec_09", "sec_07"]}]}
    answers = [
        json.dumps(first),
        f"```json\n{json.dumps(second)}\n```",
        "không phải JSON",
        '{"approved": true, "score": 9}',
        '{"slides": "sai kiểu"}',
        '{"slides": [1, {"source_section_ids": "sec_01"}]}',
        "",
    ]

    report = live.citation_report(answers, {"sec_01", "sec_02"})

    assert (report["cited"], report["valid"]) == (5, 2)
    assert report["unknown"] == ["sec_07", "sec_09"]
    assert report["uncited"] >= 1


def test_citations_of_nothing():
    assert live.citation_report([], {"sec_01"}) == {
        "slides": 0,
        "uncited": 0,
        "cited": 0,
        "valid": 0,
        "unknown": [],
    }


# --- Thông số hình -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("figure", "expected", "same"),
    [
        (
            {"kind": "function_graph", "expression": "(x-1)*(x-3)", "x_min": -1},
            {"kind": "function_graph", "expression": "x^2 - 4*x + 3"},
            True,
        ),
        (
            {"kind": "function_graph", "expression": "x^2 + 4*x + 3"},
            {"kind": "function_graph", "expression": "x^2 - 4*x + 3"},
            False,
        ),
        (
            {"kind": "variation_table", "expression": "x^2 - 4*x + 3"},
            {"kind": "function_graph", "expression": "x^2 - 4*x + 3"},
            False,
        ),
        (
            {
                "kind": "force_diagram",
                "scene": "inclined_plane",
                "angle_degrees": 30.0,
                "mass_kg": 2,
                "friction": {"static": 0.3, "kinetic": 0.2},
            },
            {"kind": "force_diagram", "angle_degrees": 30, "friction": None},
            False,
        ),
        (
            {
                "kind": "force_diagram",
                "scene": "inclined_plane",
                "angle_degrees": 30.0,
                "mass_kg": 2,
                "friction": {"static": 0.3, "kinetic": 0.2},
            },
            {"kind": "force_diagram", "friction": {"kinetic": 0.2}},
            True,
        ),
        (
            {"kind": "periodic_table", "highlighted": ["O", "H", "C"]},
            {"kind": "periodic_table", "highlighted": ["H", "C", "O"]},
            True,
        ),
        ({"kind": "molecule", "name": "Ethanol"}, {"kind": "molecule", "name": "ethanol"}, True),
        ({"kind": "molecule", "name": "methanol"}, {"kind": "molecule", "name": "ethanol"}, False),
    ],
)
def test_figure_matching(figure, expected, same):
    report = live.figure_report([_slide(1), _slide(2, **figure)], [expected])

    assert (report["expected"], report["matched"]) == (1, int(same))
    assert report["missing"] == ([] if same else [expected])
    assert len(report["extra"]) == (0 if same else 1)


def test_one_figure_matches_only_one_expectation():
    graph = {"kind": "function_graph", "expression": "x^2"}
    report = live.figure_report([_slide(1, **graph)], [graph, graph])

    assert (report["matched"], report["missing"], report["extra"]) == (1, [graph], [])


# --- Ghi lại các lần gọi -------------------------------------------------------------------------


def _client(create: Any) -> Any:
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def _usage(prompt: int, completion: int) -> SimpleNamespace:
    return SimpleNamespace(prompt_tokens=prompt, completion_tokens=completion)


async def test_recorder_keeps_the_answer_and_usage():
    reply = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="xin chào"))], usage=_usage(10, 3)
    )
    seen: list[dict] = []

    async def create(**options: Any) -> Any:
        seen.append(options)
        return reply

    client, recorder = _client(create), live.Recorder()
    recorder.watch(client, "composer")

    assert await client.chat.completions.create(model="m", temperature=0.1) is reply
    assert seen == [{"model": "m", "temperature": 0.1}]
    [call] = recorder.calls
    assert (call.label, call.answer, call.error) == ("composer", "xin chào", None)
    assert (call.prompt_tokens, call.completion_tokens) == (10, 3)
    assert call.seconds >= 0


async def test_recorder_keeps_failed_calls():
    async def create(**_: Any) -> Any:
        raise RuntimeError("503")

    client, recorder = _client(create), live.Recorder()
    recorder.watch(client, "composer")

    with pytest.raises(RuntimeError, match="503"):
        await client.chat.completions.create(model="m")
    [call] = recorder.calls
    assert "503" in call.error
    assert (call.answer, call.prompt_tokens) == ("", None)


@pytest.mark.parametrize("broken", [False, True])
async def test_recorder_passes_streams_through(broken):
    def chunk(text: str | None, usage: Any = None) -> SimpleNamespace:
        choices = [] if usage else [SimpleNamespace(delta=SimpleNamespace(content=text))]
        return SimpleNamespace(choices=choices, usage=usage)

    chunks = [chunk(None), chunk("Dàn "), chunk("ý"), chunk(None, _usage(7, 2))]
    seen: list[dict] = []

    async def stream() -> AsyncIterator[Any]:
        for item in chunks[:3]:
            yield item
        if broken:
            raise RuntimeError("đứt mạng")
        yield chunks[3]

    async def create(**options: Any) -> Any:
        seen.append(options)
        return stream()

    client, recorder = _client(create), live.Recorder()
    recorder.watch(client, "composer")
    got = []

    async def read() -> None:
        async for item in await client.chat.completions.create(model="m", stream=True):
            assert recorder.calls == []
            got.append(item)

    if broken:
        with pytest.raises(RuntimeError, match="đứt mạng"):
            await read()
    else:
        await read()

    assert got == chunks[: 3 if broken else 4]
    assert seen[0]["stream_options"] == {"include_usage": True}
    [call] = recorder.calls
    assert call.answer == "Dàn ý"
    assert call.first_token_seconds is not None
    assert call.prompt_tokens == (None if broken else 7)
    assert (call.error is not None) == broken


def test_idle_gaps_ignore_overlapping_calls():
    def call(started: float, seconds: float) -> live.Call:
        return live.Call(
            label="x",
            started=started,
            seconds=seconds,
            first_token_seconds=None,
            prompt_tokens=None,
            completion_tokens=None,
            answer="",
            error=None,
        )

    recorder = live.Recorder()
    assert recorder.gaps() == []
    # Lần dài bọc lần ngắn; ghi theo thứ tự xong trước chứ không theo lúc bắt đầu.
    recorder.calls = [call(1, 2), call(0, 10), call(5, 1), call(12, 1), call(20, 5)]
    assert recorder.gaps() == pytest.approx([2, 7])


# --- Chạy trọn một bài ---------------------------------------------------------------------------


async def test_sample_leaves_nothing_in_the_database(db_session):
    async def rows() -> list[int]:
        tables = (User, LearningMaterial, MaterialSection, Lecture)
        return [await db_session.scalar(select(func.count()).select_from(t)) for t in tables]

    before = await rows()
    [sample] = live.load_samples(["toan"])
    async with live.sample_lecture(sample, MaterialIndexer()) as (db, lecture):
        await db.commit()
        codes = await db.scalars(
            select(MaterialSection.section_code)
            .where(MaterialSection.material_id == lecture.material_id)
            .order_by(MaterialSection.section_code)
        )
        assert list(codes) == ["sec_01", "sec_02", "sec_03"]
        assert (lecture.title, lecture.objectives) == (sample.title, sample.objectives)

    assert await rows() == before


async def test_run_sample_in_mock_mode():
    [sample] = live.load_samples(["toan"])

    report = json.loads(json.dumps(await live.run_sample(sample), ensure_ascii=False))

    assert (report["name"], report["title"]) == ("toan", sample.title)
    assert report["slide_count"] == len(report["deck"]["slides"]) > 0
    assert report["calls"] == []
    assert (report["prompt_tokens"], report["completion_tokens"]) == (0, 0)
    assert report["figures"]["expected"] == 2
    assert report["outline"]


# --- Lệnh chạy -----------------------------------------------------------------------------------


def test_config_problems(monkeypatch):
    problems = " ".join(live.config_problems(settings))
    assert "LLM_MOCK_MODE" in problems and "OCR_MOCK_MODE" in problems

    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
    monkeypatch.setattr(settings, "OCR_MOCK_MODE", False)
    monkeypatch.setattr(settings, "LLM_API_KEY", "khoa-bi-mat")
    monkeypatch.setattr(settings, "LLM_BASE_URL", "https://api.runpod.ai/v2/<LLM_ENDPOINT_ID>/v1")
    [problem] = live.config_problems(settings)
    assert "LLM_BASE_URL" in problem and "khoa-bi-mat" not in problem

    monkeypatch.setattr(settings, "LLM_BASE_URL", "http://localhost:8001/v1")
    assert live.config_problems(settings) == []


def test_command_refuses_mock_mode(tmp_path):
    result = CliRunner().invoke(live.app, ["--out", str(tmp_path / "bao-cao")])

    assert result.exit_code == 1
    assert "LLM_MOCK_MODE" in result.output
    assert not (tmp_path / "bao-cao").exists()


def test_command_writes_reports_even_when_one_sample_fails(tmp_path, monkeypatch):
    done = {
        "name": "ly",
        "title": "Bài",
        "seconds": 61.5,
        "calls": [],
        "prompt_tokens": 1200,
        "completion_tokens": 340,
        "idle_gaps": [],
        "citations": {"slides": 8, "uncited": 0, "cited": 9, "valid": 7, "unknown": ["sec_09"]},
        "figures": {"expected": 2, "matched": 1, "missing": [{"kind": "lens_ray"}], "extra": []},
        "slide_count": 8,
        "needs_review": 1,
        "review_issues": [],
        "critic_scores": [],
        "outline": [],
        "deck": {},
    }

    async def run_sample(sample: Any) -> dict:
        if sample.name == "hoa":
            raise RuntimeError("máy chủ đứt")
        return done | {"name": sample.name}

    async def check_ocr() -> dict:
        return {"expected": "x", "answer": "$x$", "has_formula": True, "seconds": 1.0}

    monkeypatch.setattr(live, "config_problems", lambda _: [])
    monkeypatch.setattr(live, "run_sample", run_sample)
    monkeypatch.setattr(live, "check_ocr", check_ocr)

    result = CliRunner().invoke(live.app, ["--out", str(tmp_path)])

    assert result.exit_code == 1
    assert {p.name for p in tmp_path.iterdir()} >= {"ocr.json", "ly.json", "toan.json", "summary.md"}
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "máy chủ đứt" in summary
    assert "7/9" in summary and "1/2" in summary and "sec_09" in summary
