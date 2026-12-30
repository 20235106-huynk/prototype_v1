"""Nối một model với Vast.ai Serverless. Worker nào cũng dùng file này."""

import asyncio
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from vastai.serverless.server.worker import (
    BenchmarkConfig,
    HandlerConfig,
    Worker,
    WorkerConfig,
)

ROUTE = "/run"
Handler = Callable[[dict[str, Any]], dict[str, Any]]


class Model:
    """Nạp model rồi chạy từng việc trên một luồng riêng, để PyWorker vẫn báo được là còn sống."""

    def __init__(self, load: Callable[[], Handler], sample: dict[str, Any]) -> None:
        self._load = load
        self._sample = sample
        self._thread = ThreadPoolExecutor(max_workers=1)
        self._handler: Handler | None = None

    async def __aenter__(self) -> "Model":
        loop = asyncio.get_running_loop()
        self._handler = await loop.run_in_executor(self._thread, self._load)
        # PyWorker chỉ biết lỗi khi có exception, nên phải tự xem kết quả của lần chạy thử.
        result = await self.run(**self._sample)
        if "error" in result:
            raise RuntimeError(f"Trial run failed: {result['error']}")
        return self

    async def __aexit__(self, *_error: object) -> None:
        self._thread.shutdown(wait=False)

    async def run(self, **payload: Any) -> dict[str, Any]:
        """Đầu vào sai thì handler trả {"error": ...}. Model hỏng thì ném lỗi: PyWorker trả 500 và
        tính là việc hỏng, Vast sẽ khởi động lại worker hỏng quá nhiều."""
        assert self._handler is not None
        loop = asyncio.get_running_loop()
        try:
            return await loop.run_in_executor(self._thread, self._handler, payload)
        except Exception:
            logging.exception("Job failed")
            raise


def serve(
    load: Callable[[], Handler],
    *,
    sample: dict[str, Any],
    model_server_port: int = 0,
    health_path: str | None = None,
) -> None:
    """Chạy worker. `sample` là việc mẫu để thử model và đo tốc độ máy.

    Có `health_path` thì PyWorker hỏi máy chủ model 10 giây một lần, chết là báo Vast.
    """
    model = Model(load, sample)
    handler = HandlerConfig(
        route=ROUTE,
        allow_parallel_requests=False,
        max_queue_time=None,  # đã nhận thì làm, không trả 429 giữa chừng một cuốn sách
        remote_function=model.run,
        benchmark_config=BenchmarkConfig(dataset=[sample], runs=2, concurrency=1, do_warmup=False),
    )
    config = WorkerConfig(
        model_server_url="http://127.0.0.1",
        model_server_port=model_server_port,
        model_healthcheck_url=health_path,
        handlers=[handler],
        lifecycle=model,
    )
    Worker(config).run()
