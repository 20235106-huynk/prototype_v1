"""Chạy phần đọc file trong tiến trình con có giới hạn RAM và thời gian.

File nhỏ có thể bung ra hàng trăm MB hoặc làm thư viện đọc chạy mãi, mà thread thì không dừng được.
Tiến trình con vượt mức thì chỉ nó bị giết, giáo viên nhận câu báo 422.

SymPy (media/figures/functions.py) mở một Python mới cho mỗi phép tính. Ở đây nạp các thư viện đọc
file mất hơn một giây, nên dùng forkserver: một tiến trình nạp sẵn thư viện, mỗi lần đọc tách ra
một bản sao từ đó. Không fork thẳng từ API hay worker vì chúng có nhiều thread.
"""

import asyncio
import io
import logging
import multiprocessing
import pickle
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status

from app.domains.materials.images import ExtractedImage

logger = logging.getLogger(__name__)

# RAM được dùng thêm so với lúc mới tách ra. Hình JPEG 2000 lớn nhất được nhận (40 triệu điểm)
# tốn khoảng 600 MB, hình thường 100 triệu điểm khoảng 300 MB cộng ảnh trang vẽ ra.
MEMORY_LIMIT = 1024**3
# 30 trang có hình lớn vẽ mất chừng nửa phút.
TIME_LIMIT_SEC = 120.0
# Mỗi tiến trình API hoặc worker chỉ đọc ngần này file cùng lúc, việc sau xếp hàng.
MAX_CHILDREN = 2

_context = multiprocessing.get_context("forkserver" if sys.platform != "win32" else "spawn")
_context.set_forkserver_preload(
    ["app.domains.materials.parser", "app.domains.curricula.extraction"]
)
_threads = ThreadPoolExecutor(MAX_CHILDREN, thread_name_prefix="read-file")


async def run[**P, T](function: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    """Như asyncio.to_thread, nhưng `function` chạy trong tiến trình con.

    `function` phải nằm ở cấp module. HTTPException được ném lại nguyên vẹn.
    """
    call = partial(_run_child, function, *args, **kwargs)
    return await asyncio.get_running_loop().run_in_executor(_threads, call)


def _too_heavy() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="File quá nặng, hệ thống không đọc được. "
        "Vui lòng giảm độ phân giải của hình trong file hoặc tách thành nhiều file.",
    )


class _ReplyReader(pickle.Unpickler):
    """Chỉ nhận dữ liệu thường: tiến trình con vừa đọc file lạ nên không tin hẳn được."""

    def find_class(self, module: str, name: str) -> Any:
        if (module, name) == (ExtractedImage.__module__, ExtractedImage.__name__):
            return ExtractedImage
        raise pickle.UnpicklingError(f"Kiểu dữ liệu không được phép: {module}.{name}")


def _run_child(function: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    receiver, sender = _context.Pipe(duplex=False)
    process = _context.Process(
        target=_child_main, args=(sender, function, args, kwargs), daemon=True
    )
    try:
        process.start()
        sender.close()
        if not receiver.poll(TIME_LIMIT_SEC):
            logger.warning("%s took more than %s s", function.__name__, TIME_LIMIT_SEC)
            raise _too_heavy()
        kind, value = _ReplyReader(io.BytesIO(receiver.recv_bytes())).load()
    except EOFError as error:  # hết RAM nên bị giết, hoặc thư viện C bị sập
        logger.warning("%s died while reading a file", function.__name__)
        raise _too_heavy() from error
    finally:
        receiver.close()
        if process.pid is not None:
            process.kill()
            process.join()
            process.close()

    if kind == "ok":
        return value
    if kind == "http":
        raise HTTPException(status_code=value[0], detail=value[1])
    if kind == "memory":
        raise _too_heavy()
    raise RuntimeError(f"{function.__name__}: {value}")


# --- Chạy trong tiến trình con --------------------------------------------------------------------


def _limit_memory() -> None:
    if sys.platform != "linux":  # chỉ máy phát triển; máy chủ luôn chạy Linux
        return
    import resource

    # Thư viện nạp sẵn đã chiếm một phần không gian địa chỉ, nên cộng thêm vào mức hiện tại.
    used = int(Path("/proc/self/statm").read_text().split()[0]) * resource.getpagesize()
    limit = used + MEMORY_LIMIT
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    # Cả máy hết RAM thì Linux giết tiến trình này trước, không giết API hay worker.
    Path("/proc/self/oom_score_adj").write_text("1000")


def _child_main(
    sender: Connection, function: Callable[..., Any], args: tuple, kwargs: dict[str, Any]
) -> None:
    _limit_memory()
    try:
        reply = pickle.dumps(("ok", function(*args, **kwargs)))
    except HTTPException as error:
        reply = pickle.dumps(("http", (error.status_code, error.detail)))
    except MemoryError:
        reply = pickle.dumps(("memory", None))
    except Exception as error:
        reply = pickle.dumps(("error", f"{type(error).__name__}: {error}"))
    sender.send_bytes(reply)
