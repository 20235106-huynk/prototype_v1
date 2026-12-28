"""Chạy thử OCR và quy trình soạn bài bằng model thật trên Runpod/vLLM rồi ghi báo cáo."""

from __future__ import annotations

import asyncio
import io
import json
import math
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Annotated, Any

import sympy as sp
import typer
from PIL import Image
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings, settings
from app.core.llm_json import extract_json
from app.domains.auth.models import User, UserRole
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture
from app.domains.materials.indexer import MaterialIndexer
from app.domains.materials.models import LearningMaterial
from app.domains.materials.ocr import OCRService
from app.media.figures.expression import parse_expression
from app.media.figures.spec import load_molecules
from app.media.formula_image import render_formula
from app.media.slide_spec import SlideSpec

SAMPLES_DIR = Path(__file__).parent / "live_samples"
FORMULA_LATEX = r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}"

app = typer.Typer(help="Thử model LLM/OCR thật với các bài mẫu và ghi báo cáo.")


class SampleSection(BaseModel):
    heading: str
    content: str


class Sample(BaseModel):
    name: str
    title: str
    subject_pack: str
    grade_level: str
    duration_minutes: int
    objectives: list[str]
    sections: list[SampleSection]
    expected_figures: list[dict[str, Any]]


def load_samples(names: list[str] | None = None) -> list[Sample]:
    """Đọc các bài mẫu trong `live_samples/`, sắp theo tên file."""
    available: dict[str, Sample] = {}
    for path in sorted(SAMPLES_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        available[path.stem] = Sample(name=path.stem, **data)

    if names is None:
        return list(available.values())

    unknown = [name for name in names if name not in available]
    if unknown:
        valid = ", ".join(available)
        raise ValueError(f"Không có bài mẫu {', '.join(unknown)}. Các bài có sẵn: {valid}")
    return [available[name] for name in names]


def config_problems(config: Settings) -> list[str]:
    """Liệt kê các lý do cấu hình hiện tại chưa gọi được model thật."""
    problems: list[str] = []
    if config.LLM_MOCK_MODE:
        problems.append("LLM_MOCK_MODE đang bật (cần đặt LLM_MOCK_MODE=false).")
    if config.OCR_MOCK_MODE:
        problems.append("OCR_MOCK_MODE đang bật (cần đặt OCR_MOCK_MODE=false).")
    if "<" in config.LLM_BASE_URL:
        problems.append("LLM_BASE_URL vẫn còn chỗ giữ chỗ '<...>' chưa điền địa chỉ thật.")
    return problems


@dataclass
class Call:
    label: str
    started: float
    seconds: float
    first_token_seconds: float | None
    prompt_tokens: int | None
    completion_tokens: int | None
    answer: str
    error: str | None


class Recorder:
    """Bọc `AsyncOpenAI.chat.completions.create` để ghi thời gian, token và nội dung trả về."""

    def __init__(self) -> None:
        self.calls: list[Call] = []

    def watch(self, client: Any, label: str) -> None:
        original_create = client.chat.completions.create

        async def wrapped_create(**kwargs: Any) -> Any:
            started = time.monotonic()
            if kwargs.get("stream"):
                stream_opts = dict(kwargs.get("stream_options") or {})
                stream_opts["include_usage"] = True
                kwargs = {**kwargs, "stream_options": stream_opts}
                try:
                    stream = await original_create(**kwargs)
                except Exception as exc:
                    self.calls.append(
                        Call(
                            label=label,
                            started=started,
                            seconds=time.monotonic() - started,
                            first_token_seconds=None,
                            prompt_tokens=None,
                            completion_tokens=None,
                            answer="",
                            error=str(exc),
                        )
                    )
                    raise
                return self._wrap_stream(stream, label, started)

            try:
                response = await original_create(**kwargs)
            except Exception as exc:
                self.calls.append(
                    Call(
                        label=label,
                        started=started,
                        seconds=time.monotonic() - started,
                        first_token_seconds=None,
                        prompt_tokens=None,
                        completion_tokens=None,
                        answer="",
                        error=str(exc),
                    )
                )
                raise

            choices = getattr(response, "choices", None) or []
            message = getattr(choices[0], "message", None) if choices else None
            answer = (getattr(message, "content", None) or "") if message else ""
            usage = getattr(response, "usage", None)
            self.calls.append(
                Call(
                    label=label,
                    started=started,
                    seconds=time.monotonic() - started,
                    first_token_seconds=None,
                    prompt_tokens=getattr(usage, "prompt_tokens", None) if usage else None,
                    completion_tokens=getattr(usage, "completion_tokens", None) if usage else None,
                    answer=answer,
                    error=None,
                )
            )
            return response

        client.chat.completions.create = wrapped_create

    def _wrap_stream(
        self, stream: AsyncIterator[Any], label: str, started: float
    ) -> AsyncIterator[Any]:
        async def iterate() -> AsyncIterator[Any]:
            parts: list[str] = []
            first_token: float | None = None
            prompt_tokens: int | None = None
            completion_tokens: int | None = None
            error: str | None = None
            try:
                async for chunk in stream:
                    choices = getattr(chunk, "choices", None) or []
                    if choices:
                        delta = getattr(choices[0], "delta", None)
                        content = getattr(delta, "content", None) if delta else None
                        if content:
                            if first_token is None:
                                first_token = time.monotonic() - started
                            parts.append(content)
                    usage = getattr(chunk, "usage", None)
                    if usage is not None:
                        prompt_tokens = getattr(usage, "prompt_tokens", prompt_tokens)
                        completion_tokens = getattr(usage, "completion_tokens", completion_tokens)
                    yield chunk
            except Exception as exc:
                error = str(exc)
                raise
            finally:
                self.calls.append(
                    Call(
                        label=label,
                        started=started,
                        seconds=time.monotonic() - started,
                        first_token_seconds=first_token,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        answer="".join(parts),
                        error=error,
                    )
                )

        return iterate()

    def gaps(self) -> list[float]:
        """Số giây máy chủ rảnh giữa các lần gọi (bỏ qua khoảng chồng nhau)."""
        if not self.calls:
            return []
        ordered = sorted(self.calls, key=lambda c: c.started)
        result: list[float] = []
        max_end = ordered[0].started + max(0.0, ordered[0].seconds)
        for call in ordered[1:]:
            if call.started > max_end:
                result.append(call.started - max_end)
            end = call.started + max(0.0, call.seconds)
            if end > max_end:
                max_end = end
        return result


def citation_report(answers: list[str], valid_codes: set[str]) -> dict[str, Any]:
    """Đọc các câu trả lời JSON thô của LLM để đếm trích nguồn và mã bịa."""
    slides_count = 0
    uncited = 0
    cited = 0
    valid = 0
    unknown: set[str] = set()

    for raw in answers:
        if not raw or not raw.strip():
            continue
        try:
            data = json.loads(extract_json(raw))
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        slides = data.get("slides")
        if not isinstance(slides, list):
            continue

        for item in slides:
            if not isinstance(item, dict):
                continue
            slides_count += 1
            raw_ids = item.get("source_section_ids")
            if not isinstance(raw_ids, list):
                uncited += 1
                continue
            codes = [code.strip(" []") for code in raw_ids if isinstance(code, str)]
            codes = [code for code in codes if code]
            if not codes:
                uncited += 1
                continue
            for code in codes:
                cited += 1
                if code in valid_codes:
                    valid += 1
                else:
                    unknown.add(code)

    return {
        "slides": slides_count,
        "uncited": uncited,
        "cited": cited,
        "valid": valid,
        "unknown": sorted(unknown),
    }


def _match_value(
    actual: Any, expected: Any, *, key: str | None = None, kind: str | None = None
) -> bool:
    if expected is None:
        return actual is None
    if actual is None:
        return False

    if key == "expression" and isinstance(actual, str) and isinstance(expected, str):
        try:
            diff = sp.simplify(parse_expression(actual) - parse_expression(expected))
            return bool(diff == 0)
        except Exception:
            return False

    if kind == "molecule" and key == "name" and isinstance(actual, str) and isinstance(expected, str):
        molecules = load_molecules()
        mol_a = molecules.get(actual.casefold())
        mol_b = molecules.get(expected.casefold())
        if mol_a is not None and mol_b is not None:
            return mol_a["name"] == mol_b["name"]
        return actual.casefold() == expected.casefold()

    if key == "highlighted" and isinstance(actual, list) and isinstance(expected, list):
        return sorted(map(str, actual)) == sorted(map(str, expected))

    if (
        isinstance(actual, (int, float))
        and isinstance(expected, (int, float))
        and not isinstance(actual, bool)
        and not isinstance(expected, bool)
    ):
        return math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-9)

    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False
        return all(
            k in actual and _match_value(actual[k], v, key=k, kind=kind)
            for k, v in expected.items()
        )

    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(_match_value(a, e, kind=kind) for a, e in zip(actual, expected, strict=True))

    return bool(actual == expected)


def _figure_matches(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    kind = expected.get("kind") or actual.get("kind")
    return _match_value(actual, expected, kind=kind)


def figure_report(slides: list[SlideSpec], expected: list[dict[str, Any]]) -> dict[str, Any]:
    """Đối chiếu thông số hình trên slide với danh sách hình kỳ vọng."""
    actual_figures = [slide.figure.model_dump() for slide in slides if slide.figure is not None]
    used = [False] * len(actual_figures)
    matched = 0
    missing: list[dict[str, Any]] = []

    for exp in expected:
        found_idx = next(
            (
                idx
                for idx, actual in enumerate(actual_figures)
                if not used[idx] and _figure_matches(actual, exp)
            ),
            None,
        )
        if found_idx is not None:
            used[found_idx] = True
            matched += 1
        else:
            missing.append(exp)

    extra = [actual for idx, actual in enumerate(actual_figures) if not used[idx]]
    return {
        "expected": len(expected),
        "matched": matched,
        "missing": missing,
        "extra": extra,
    }


@asynccontextmanager
async def sample_lecture(
    sample: Sample, indexer: MaterialIndexer
) -> AsyncIterator[tuple[AsyncSession, Lecture]]:
    """Tạo user, tài liệu, các mục `sec_XX` và bài giảng trong một giao dịch luôn rollback."""
    raw_sections = [
        {
            "heading": sec.heading,
            "content": sec.content,
            "page_start": None,
            "page_end": None,
        }
        for sec in sample.sections
    ]
    described = await indexer.describe_sections(raw_sections)

    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                async with AsyncSession(
                    bind=connection,
                    join_transaction_mode="create_savepoint",
                    expire_on_commit=False,
                    autoflush=False,
                ) as db:
                    user = User(
                        email=f"live-verify-{uuid.uuid4()}@example.com",
                        hashed_password="not-a-real-hash",
                        role=UserRole.USER,
                        credit_balance=0,
                    )
                    db.add(user)
                    await db.flush()

                    material = LearningMaterial(
                        user_id=user.id,
                        filename=f"{sample.name}.json",
                        content_type="application/json",
                        file_size=1,
                        storage_key=f"live-verify/{sample.name}.json",
                    )
                    db.add(material)
                    await db.flush()

                    await indexer.add_sections(db, material=material, sections=described)

                    lecture = Lecture(
                        user_id=user.id,
                        material_id=material.id,
                        title=sample.title,
                        subject_pack=sample.subject_pack,
                        grade_level=sample.grade_level,
                        duration_minutes=sample.duration_minutes,
                        objectives=list(sample.objectives),
                    )
                    db.add(lecture)
                    await db.flush()

                    yield db, lecture
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


async def run_sample(sample: Sample) -> dict[str, Any]:
    """Soạn dàn ý rồi soạn slide cho một bài mẫu, ghi lại toàn bộ lần gọi LLM."""
    recorder = Recorder()
    indexer = MaterialIndexer()
    composer = LectureComposer(indexer=indexer)
    recorder.watch(composer._client, "composer")
    if indexer._llm_client is not None:
        recorder.watch(indexer._llm_client, "indexer")

    async def noop_event(_event: str, _payload: dict[str, Any]) -> None:
        return None

    async with sample_lecture(sample, indexer) as (db, lecture):
        started = time.monotonic()
        outline, _ = await composer.propose_outline(db=db, lecture=lecture, on_event=noop_event)
        deck, slides_trace = await composer.write_slides(
            db=db, lecture=lecture, outline=outline, on_event=noop_event
        )
        seconds = time.monotonic() - started

    valid_codes = {f"sec_{idx:02d}" for idx in range(1, len(sample.sections) + 1)}
    calls_out = [
        {k: v for k, v in asdict(call).items() if k != "answer"} for call in recorder.calls
    ]
    review_issues = [
        {"slide_number": slide.slide_number, "issues": list(slide.grounding_issues)}
        for slide in deck.slides
        if slide.grounding_issues
    ]
    critic_scores = [entry["score"] for entry in slides_trace if "score" in entry]

    return {
        "name": sample.name,
        "title": sample.title,
        "seconds": round(seconds, 2),
        "calls": calls_out,
        "prompt_tokens": sum(c.prompt_tokens or 0 for c in recorder.calls),
        "completion_tokens": sum(c.completion_tokens or 0 for c in recorder.calls),
        "idle_gaps": recorder.gaps(),
        "citations": citation_report([c.answer for c in recorder.calls], valid_codes),
        "figures": figure_report(deck.slides, sample.expected_figures),
        "slide_count": len(deck.slides),
        "needs_review": sum(1 for s in deck.slides if s.grounding_status == "needs_review"),
        "review_issues": review_issues,
        "critic_scores": critic_scores,
        "outline": [item.model_dump() for item in outline],
        "deck": deck.model_dump(mode="json"),
    }


async def check_ocr() -> dict[str, Any]:
    """Vẽ ảnh công thức nghiệm bậc hai lên nền trắng rồi gửi qua OCRService."""
    png_bytes = render_formula(FORMULA_LATEX, color="black")
    if png_bytes is None:
        raise RuntimeError("Không vẽ được ảnh công thức mẫu.")

    with Image.open(io.BytesIO(png_bytes)).convert("RGBA") as fg:
        bg = Image.new("RGBA", fg.size, (255, 255, 255, 255))
        composed = Image.alpha_composite(bg, fg).convert("RGB")
        buf = io.BytesIO()
        composed.save(buf, format="PNG")
        white_bg_bytes = buf.getvalue()

    started = time.monotonic()
    answer = await OCRService().extract_markdown_from_image(
        image_bytes=white_bg_bytes, mime_type="image/png", page_label="Công thức mẫu"
    )
    seconds = time.monotonic() - started
    return {
        "expected": FORMULA_LATEX,
        "answer": answer,
        "has_formula": "$" in answer,
        "seconds": round(seconds, 2),
    }


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _build_summary(ocr_result: dict[str, Any], sample_results: list[dict[str, Any]]) -> str:
    lines = [
        "# Báo cáo thử model thật",
        "",
        "## Kết quả từng bài",
        "",
        "| Bài | Số slide | Trích nguồn | Mã bịa | Hình | Cần xem lại | Thời gian (s) | Token vào/ra |",
        "|---|---:|---:|---|---:|---:|---:|---:|",
    ]
    all_gaps: list[float] = []
    # OCR chạy trước mọi bài nên lần gọi đầu tiên là OCR, trừ khi OCR lỗi.
    first_call_seconds: float | None = ocr_result.get("seconds")
    errors: list[str] = []

    for item in sample_results:
        name = item["name"]
        if "error" in item:
            lines.append(f"| {name} | — | — | — | — | — | — | Lỗi |")
            errors.append(f"- **{name}**: {item['error']}")
            continue

        cit = item["citations"]
        fig = item["figures"]
        unknown = ", ".join(cit["unknown"]) if cit["unknown"] else "—"
        lines.append(
            f"| {name} | {item['slide_count']} | {cit['valid']}/{cit['cited']} | {unknown} | "
            f"{fig['matched']}/{fig['expected']} | {item['needs_review']} | "
            f"{item['seconds']:.1f} | {item['prompt_tokens']}/{item['completion_tokens']} |"
        )
        all_gaps.extend(item.get("idle_gaps") or [])
        if first_call_seconds is None and item.get("calls"):
            first_call_seconds = item["calls"][0].get("seconds")

    lines.extend(["", "## Kiểm tra OCR", ""])
    if "error" in ocr_result:
        lines.append(f"- Lỗi OCR: {ocr_result['error']}")
    else:
        lines.extend(
            [
                f"- Công thức gốc: `{ocr_result['expected']}`",
                f"- Có dấu `$`: {'Có' if ocr_result['has_formula'] else 'Không'}",
                f"- Thời gian: {ocr_result['seconds']:.2f}s",
                f"- Kết quả nhận được: {ocr_result['answer']}",
            ]
        )

    max_gap = max(all_gaps, default=0.0)
    first_call_text = f"{first_call_seconds:.2f}s" if first_call_seconds is not None else "—"
    lines.extend(
        [
            "",
            "## Thời gian chờ & cold start",
            "",
            f"- Khoảng rảnh dài nhất giữa các lần gọi: {max_gap:.2f}s",
            f"- Thời gian lần gọi model đầu tiên (gồm cold start nếu có): {first_call_text}",
        ]
    )

    if errors:
        lines.extend(["", "## Lỗi", "", *errors])

    return "\n".join(lines) + "\n"


async def _run_all(out: Path, samples: list[Sample]) -> bool:
    failed = False

    try:
        ocr_result = await check_ocr()
    except Exception as exc:
        ocr_result = {"error": str(exc)}
        failed = True
    _write_json(out / "ocr.json", ocr_result)

    sample_results: list[dict[str, Any]] = []
    for sample in samples:
        try:
            result = await run_sample(sample)
        except Exception as exc:
            result = {"name": sample.name, "title": sample.title, "error": str(exc)}
            failed = True
        sample_results.append(result)
        _write_json(out / f"{sample.name}.json", result)

    (out / "summary.md").write_text(_build_summary(ocr_result, sample_results), encoding="utf-8")
    return failed


@app.command()
def main(
    out: Annotated[Path, typer.Option("--out", help="Thư mục ghi báo cáo.")],
    sample: Annotated[
        list[str] | None,
        typer.Option("--sample", help="Tên bài mẫu muốn chạy (lặp lại được; mặc định cả 3)."),
    ] = None,
) -> None:
    """Chạy thử OCR và soạn bài bằng model thật rồi ghi báo cáo ra `--out`."""
    problems = config_problems(settings)
    if problems:
        for problem in problems:
            typer.echo(problem, err=True)
        raise typer.Exit(code=1)

    try:
        samples = load_samples(sample or None)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    out.mkdir(parents=True, exist_ok=True)
    failed = asyncio.run(_run_all(out, samples))
    if failed:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
