"""Chạy isolated.py thật cạnh các module giả, mỗi tình huống một tiến trình Python riêng."""

import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve()
SOURCE = HERE.parents[2] / "apps/api/app/domains/materials/isolated.py"

# Nạp sẵn trong forkserver, nên bản vá ở đây có tác dụng trong tiến trình con.
PARSER = '''
import os, pathlib, resource, time
from fastapi import HTTPException

def slow(folder):
    pathlib.Path(folder, str(os.getpid())).touch()
    time.sleep(30)

def refuse():
    raise HTTPException(status_code=422, detail="bị hỏng")

def soft_limit():
    return resource.getrlimit(resource.RLIMIT_AS)[0]

def _fail(error):
    def call(*args, **kwargs):
        raise error
    return call

if os.environ.get("FAULT") == "oom":
    pathlib.Path.write_text = _fail(PermissionError("read-only"))
if os.environ.get("FAULT") == "rlimit":
    resource.setrlimit = _fail(OSError("refused"))
'''


async def raises(kind, call):
    try:
        await call
    except Exception as error:
        assert type(error) is kind, repr(error)
        return error
    raise AssertionError(f"không ném {kind.__name__}")


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


async def wait_until(done, seconds: float) -> None:
    end = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < end, "chờ quá lâu"
        await asyncio.sleep(0.05)


async def basic(isolated, parser) -> None:
    big = await isolated.run(bytes, 5_000_000)
    assert len(big) == 5_000_000
    from fastapi import HTTPException

    assert (await raises(HTTPException, isolated.run(parser.refuse))).detail == "bị hỏng"
    heavy = await raises(HTTPException, isolated.run(bytearray, 2 * isolated.MEMORY_LIMIT))
    assert "quá nặng" in heavy.detail
    await raises(HTTPException, isolated.run(os._exit, 9))
    isolated.TIME_LIMIT_SEC = 0.5
    start = time.monotonic()
    late = await raises(HTTPException, isolated.run(time.sleep, 30))
    assert "quá nặng" in late.detail and time.monotonic() - start < 5


async def cancel(isolated, parser) -> None:
    await isolated.run(int, "1")  # forkserver nạp xong rồi mới đo
    with tempfile.TemporaryDirectory() as folder:
        tasks = [asyncio.create_task(isolated.run(parser.slow, folder)) for _ in range(3)]
        await wait_until(lambda: len(os.listdir(folder)) == isolated.MAX_CHILDREN, 10)
        for task in tasks:
            task.cancel()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        assert all(isinstance(r, asyncio.CancelledError) for r in results), results

        start = time.monotonic()
        assert await isolated.run(int, "7") == 7
        assert time.monotonic() - start < 3, "việc đã hủy vẫn chiếm chỗ"
        pids = [int(name) for name in os.listdir(folder)]
        assert len(pids) == isolated.MAX_CHILDREN, "việc đang chờ bị hủy mà vẫn chạy"
        await wait_until(lambda: not any(map(alive, pids)), 3)


async def quit_early(isolated, parser) -> None:
    """Hủy rồi thoát ngay: Python không được chờ tiến trình con (đo ở main)."""
    with tempfile.TemporaryDirectory() as folder:
        task = asyncio.create_task(isolated.run(parser.slow, folder))
        await wait_until(lambda: os.listdir(folder), 15)
        task.cancel()


async def hard_limit(isolated, parser) -> None:
    import resource

    assert await isolated.run(parser.soft_limit) <= resource.getrlimit(resource.RLIMIT_AS)[1]


async def oom(isolated, parser) -> None:
    assert await isolated.run(int, "7") == 7


async def rlimit(isolated, parser) -> None:
    assert "refused" in str(await raises(RuntimeError, isolated.run(int, "7")))


CASES = [basic, cancel, quit_early, hard_limit, oom, rlimit]


def child(name: str) -> None:
    if name == "hard_limit":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (900 * 1024**2,) * 2)
    from app.domains.materials import isolated, parser

    asyncio.run(globals()[name](isolated, parser))


def main() -> int:
    failed = 0
    with tempfile.TemporaryDirectory() as root:
        for package in ("app", "app/domains", "app/domains/materials", "app/domains/curricula"):
            Path(root, package).mkdir()
            Path(root, package, "__init__.py").touch()
        materials = Path(root, "app/domains/materials")
        shutil.copy(SOURCE, materials)
        (materials / "images.py").write_text("class ExtractedImage: ...\n")
        (materials / "parser.py").write_text(PARSER)
        Path(root, "app/domains/curricula/extraction.py").touch()
        for case in CASES:
            env = os.environ | {"PYTHONPATH": root, "FAULT": case.__name__}
            start = time.monotonic()
            command = [sys.executable, str(HERE), case.__name__]
            try:
                done = subprocess.run(command, env=env, capture_output=True, text=True, timeout=60)
                problem = "" if done.returncode == 0 else done.stderr[-1500:]
            except subprocess.TimeoutExpired:
                problem = "quá 60 giây"
            if case is quit_early and time.monotonic() - start > 15:
                problem += "thoát quá chậm"
            failed += bool(problem)
            print("FAIL" if problem else "ok", case.__name__, problem)
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        child(sys.argv[1])
    else:
        sys.exit(main())
