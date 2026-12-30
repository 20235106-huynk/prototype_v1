"""Đọc chữ một trang: worker PaddleOCR-VL, LLM dự phòng, và khi model bỏ dở giữa chừng."""

from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import HTTPException

from app.core.config import Settings, settings
from app.core.runpod import RunpodQueueClient
from app.core.temporary_errors import RemoteJobFailed, RemoteJobTimedOut
from app.domains.materials import indexing, ocr
from app.domains.materials.ocr import LLM_MAX_TOKENS, OCRService
from app.domains.materials.parser import DocumentProcessor
from tests.sample_files import make_image, make_pdf

MATERIALS = "/api/v1/materials"


class Answers:
    """Trả lần lượt từng câu trả lời, gặp lỗi thì ném. Ghi lại các lần được hỏi."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []

    def take(self, call: dict[str, Any]) -> Any:
        self.calls.append(call)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch) -> Answers:
    fake = Answers()

    async def run(self: RunpodQueueClient, payload: dict, **options: Any) -> dict:
        return fake.take({"url": self.base_url, "payload": payload, **options})

    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", run)
    monkeypatch.setattr(settings, "OCR_MOCK_MODE", False)
    monkeypatch.setattr(settings, "OCR_PROVIDER", "runpod_queue")
    monkeypatch.setattr(settings, "OCR_BASE_URL", "https://runpod.test/v2/ocr")
    return fake


def _llm(monkeypatch: pytest.MonkeyPatch, *answers: tuple[str, str]) -> tuple[OCRService, Answers]:
    """OCRService dùng LLM giả. Mỗi câu trả lời là (finish_reason, chữ)."""
    fake = Answers(*answers)

    async def create(**request: Any) -> SimpleNamespace:
        finish_reason, content = fake.take(request)
        message = SimpleNamespace(content=content)
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason=finish_reason, message=message)]
        )

    monkeypatch.setattr(settings, "OCR_MOCK_MODE", False)
    monkeypatch.setattr(settings, "OCR_PROVIDER", "vlm_openai")
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(ocr, "AsyncOpenAI", lambda **_options: client)
    return OCRService(), fake


async def _read(service: OCRService, label: str = "Page 8") -> str:
    return await service.extract_markdown_from_image(image_bytes=b"anh", page_label=label)


async def test_worker_reads_a_page(worker: Answers):
    worker.answers = [{"markdown": "# Mệnh đề\n"}]

    assert await _read(OCRService()) == "# Mệnh đề"
    [call] = worker.calls
    assert call["url"] == "https://runpod.test/v2/ocr"
    assert call["payload"] == {"image_base64": "YW5o", "mime_type": "image/png"}


async def test_other_files_open_without_any_key(monkeypatch: pytest.MonkeyPatch):
    """.env mẫu chọn worker OCR mà chưa có khóa nào: vẫn phải đọc được file chữ."""
    monkeypatch.setattr(settings, "OCR_PROVIDER", "runpod_queue")
    monkeypatch.setattr(settings, "OCR_API_KEY", "")
    monkeypatch.setattr(settings, "RUNPOD_API_KEY", "")
    result = await DocumentProcessor().process(filename="bai.md", content=b"# Bai 1")
    assert result.sections


async def test_page_without_text_is_not_an_error(worker: Answers):
    worker.answers = [{"markdown": ""}]
    assert await _read(OCRService()) == ""
    assert len(worker.calls) == 1


@pytest.mark.parametrize("bad", [RemoteJobFailed("hết VRAM"), {"output": None}])
async def test_failed_page_is_read_again(worker: Answers, bad: Any):
    worker.answers = [bad, {"markdown": "Chữ."}]
    assert await _read(OCRService()) == "Chữ."


async def test_page_that_keeps_failing_is_named(worker: Answers):
    worker.answers = [RemoteJobFailed("lỗi"), RemoteJobFailed("lỗi")]

    with pytest.raises(HTTPException) as caught:
        await _read(OCRService())

    assert caught.value.status_code == 422
    assert "Không đọc được trang 8" in caught.value.detail


async def test_timeout_is_not_repeated(worker: Answers):
    worker.answers = [RemoteJobTimedOut("quá giờ")]
    with pytest.raises(RemoteJobTimedOut):
        await _read(OCRService())


async def test_llm_that_never_stops_is_asked_again(monkeypatch: pytest.MonkeyPatch):
    service, llm = _llm(monkeypatch, ("length", ""), ("stop", "Chữ."))

    assert await _read(service) == "Chữ."
    assert [call["max_tokens"] for call in llm.calls] == [LLM_MAX_TOKENS] * 2


async def test_unfinished_llm_page_is_not_saved_as_read(monkeypatch: pytest.MonkeyPatch):
    service, _ = _llm(monkeypatch, ("length", "Nửa trang"), ("length", ""))
    with pytest.raises(HTTPException, match="trang 8"):
        await _read(service)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"LLM_REASONING_EFFORT": "low"}, {"max_tokens": 10, "reasoning_effort": "none"}),
        ({"LLM_REASONING_EFFORT": ""}, {"max_tokens": 10}),
        ({"LLM_REASONING_EFFORT": "low", "OCR_MODEL": "khac"}, {"max_tokens": 10}),
    ],
)
def test_reasoning_is_off_only_where_it_is_supported(values: dict, expected: dict):
    config = Settings(_env_file=None, **({"OCR_BASE_URL": "", "OCR_MODEL": ""} | values))
    assert config.ocr_request_options(max_tokens=10) == expected


def test_worker_needs_its_address():
    options = {"OCR_PROVIDER": "runpod_queue", "OCR_MOCK_MODE": False}
    with pytest.raises(ValueError, match="OCR_BASE_URL"):
        Settings(_env_file=None, OCR_BASE_URL="", **options)
    assert Settings(_env_file=None, OCR_BASE_URL="https://x.test", **options).ocr_starts_cold


@pytest.mark.parametrize(
    ("name", "data"), [("trang.png", make_image()), ("trang.pdf", make_pdf([""]))]
)
async def test_one_page_is_read_in_the_background_when_the_gpu_may_be_asleep(
    client: httpx.AsyncClient,
    user_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    worker: Answers,
    name: str,
    data: bytes,
):
    class Queue:
        async def enqueue_job(self, *_args: Any, **_options: Any) -> None:
            pass

    async def get_pool() -> Queue:
        return Queue()

    monkeypatch.setattr(indexing, "get_arq_pool", get_pool)

    response = await client.post(
        f"{MATERIALS}/upload", files={"file": (name, data)}, headers=user_headers
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["filename"], body["indexing_status"]) == ("trang.pdf", "processing")
    assert worker.calls == []


async def test_failing_page_fails_the_whole_reading(worker: Answers):
    """Trang scan lỗi thì cả lần đọc báo lỗi, không lặng lẽ thiếu một trang."""
    worker.answers = [RemoteJobFailed("lỗi"), RemoteJobFailed("lỗi")]
    with pytest.raises(HTTPException, match="trang 1"):
        await DocumentProcessor().process(filename="sach.pdf", content=make_pdf([""]))
