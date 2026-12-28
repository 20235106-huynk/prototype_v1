"""Worker hình trên Runpod, chạy với torch và diffusers giả vì máy test không có GPU."""

import base64
import importlib.util
import io
import sys
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from PIL import Image

WORKER = Path(__file__).parents[3] / "infra/runpod/image_worker"


class OutOfMemoryError(RuntimeError):
    pass


class Gpu:
    """Ghi lại mọi việc worker làm với GPU."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.loaded: list[tuple[str, dict[str, Any]]] = []
        self.no_grad = False
        self.cleared: list[bool] = []  # lúc dọn có đang xử lý ngoại lệ không
        self.pipe_error: Exception | None = None
        self.background_error: Exception | None = None

    def pipe(self, **options: Any) -> SimpleNamespace:
        assert self.no_grad, "pipe phải chạy trong torch.inference_mode()"
        self.calls.append(options)
        if self.pipe_error:
            raise self.pipe_error
        return SimpleNamespace(images=[Image.new("RGB", (options["width"], options["height"]))])

    def remove_background(self, image: Image.Image) -> Image.Image:
        if self.background_error:
            raise self.background_error
        return image.convert("RGBA")

    def empty_cache(self) -> None:
        self.cleared.append(sys.exc_info()[0] is not None)


@pytest.fixture
def gpu() -> Gpu:
    return Gpu()


@pytest.fixture
def worker(gpu: Gpu, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    class Pipeline:
        @classmethod
        def from_pretrained(cls, model_id: str, **options: Any) -> "Pipeline":
            gpu.loaded.append((model_id, options))
            return cls()

        def to(self, device: str) -> "Pipeline":
            assert device == "cuda"
            return self

        def __call__(self, **options: Any) -> SimpleNamespace:
            return gpu.pipe(**options)

    @contextmanager
    def inference_mode():
        gpu.no_grad = True
        try:
            yield
        finally:
            gpu.no_grad = False

    fakes = {
        "torch": SimpleNamespace(
            bfloat16="bfloat16",
            inference_mode=inference_mode,
            cuda=SimpleNamespace(OutOfMemoryError=OutOfMemoryError, empty_cache=gpu.empty_cache),
        ),
        "diffusers": SimpleNamespace(Flux2KleinPipeline=Pipeline),
        "runpod": SimpleNamespace(serverless=SimpleNamespace(start=lambda _: None)),
        "background": SimpleNamespace(remove_background=gpu.remove_background),
    }
    for name, module in fakes.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.delenv("IMAGE_MODEL_ID", raising=False)
    spec = importlib.util.spec_from_file_location("image_worker_handler", WORKER / "handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def opened(result: dict[str, Any]) -> Image.Image:
    assert result["format"] == "png", result
    return Image.open(io.BytesIO(base64.b64decode(result["image_base64"])))


def test_default_model_and_settings(worker, gpu):
    result = worker.handler({"input": {"prompt": "a leaf"}})

    assert gpu.loaded == [("black-forest-labs/FLUX.2-klein-4B", {"torch_dtype": "bfloat16"})]
    assert opened(result).size == (1024, 768)
    [call] = gpu.calls
    assert (call["num_inference_steps"], call["guidance_scale"]) == (4, 1.0)
    assert gpu.cleared == []


@pytest.mark.parametrize(
    ("value", "size"),
    [
        (1024, 1024),
        (1000, 992),
        (5000, 1280),
        (-5, 256),
        (0, 256),
        (257, 256),
        ("800", 800),
        (900.7, 896),
        ("abc", 768),
        (None, 768),
        (float("nan"), 768),
        (float("inf"), 768),
        ([], 768),
    ],
)
def test_safe_size(worker, value, size):
    assert worker.safe_size(value, 768) == size


def test_odd_size_is_fixed_before_drawing(worker, gpu):
    worker.handler({"input": {"prompt": "a leaf", "width": 4000, "height": "x"}})

    assert (gpu.calls[0]["width"], gpu.calls[0]["height"]) == (1280, 768)


def test_out_of_memory_keeps_the_worker_alive(worker, gpu):
    gpu.pipe_error = OutOfMemoryError("CUDA out of memory. Tried to allocate 20 GiB")
    failed = worker.handler({"input": {"prompt": "a leaf"}})

    assert "out of memory" in failed["error"].lower()
    assert "image_base64" not in failed
    # Trong khối except, traceback còn giữ tensor nên dọn lúc đó không giải phóng được gì.
    assert gpu.cleared == [False]

    gpu.pipe_error = None
    assert opened(worker.handler({"input": {"prompt": "a leaf"}})).mode == "RGB"


def test_out_of_memory_while_removing_background(worker, gpu):
    gpu.background_error = OutOfMemoryError("CUDA out of memory")
    result = worker.handler({"input": {"prompt": "a leaf", "transparent_bg": True}})

    assert "out of memory" in result["error"].lower()
    assert gpu.cleared == [False]


def test_other_errors_still_fail_the_job(worker, gpu):
    gpu.background_error = ValueError("bad mask")
    with pytest.raises(ValueError, match="bad mask"):
        worker.handler({"input": {"prompt": "a leaf", "transparent_bg": True}})


def test_transparent_background_and_missing_prompt(worker, gpu):
    sticker = worker.handler({"input": {"prompt": "a leaf", "transparent_bg": True}})
    assert opened(sticker).mode == "RGBA"

    assert "prompt" in worker.handler({"input": {"prompt": "  "}})["error"]
    assert len(gpu.calls) == 1


def test_diffusers_version_is_pinned():
    assert '"diffusers==0.43.0"' in (WORKER / "Dockerfile").read_text()
