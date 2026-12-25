"""Chạy ffmpeg: bấm Dừng thì tiến trình con phải tắt theo."""

import asyncio
import os
from pathlib import Path

import pytest

from app.media.ffmpeg import run_ffmpeg


def _fake_ffmpeg(folder: Path, monkeypatch: pytest.MonkeyPatch, script: str) -> None:
    """Thay ffmpeg bằng một script shell, để test không cần cài ffmpeg."""
    program = folder / "ffmpeg"
    program.write_text(f"#!/bin/sh\n{script}\n")
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")


@pytest.mark.parametrize(
    ("command", "stdin"),
    # "yes" in ra không ngừng: stdout đầy mà chưa ai đọc cũng không được làm việc hủy bị treo.
    [("sleep 60", None), ("yes", None), ("sleep 60", b"x" * 1_000_000)],
    ids=["silent", "endless-output", "unread-input"],
)
async def test_cancelling_kills_the_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str, stdin: bytes | None
):
    pid_file = tmp_path / "pid"
    # exec giữ nguyên pid, nên pid ghi ra chính là của lệnh chạy lâu.
    save_pid = f'echo $$ > "{pid_file}.new"\nmv "{pid_file}.new" "{pid_file}"'
    _fake_ffmpeg(tmp_path, monkeypatch, f"{save_pid}\nexec {command}")
    task = asyncio.create_task(run_ffmpeg("-y", stdin=stdin))
    async with asyncio.timeout(20):
        while not pid_file.exists():
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.2)  # để "yes" kịp làm đầy stdout
        pid = int(pid_file.read_text())
        os.kill(pid, 0)  # còn sống

        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


async def test_failure_carries_the_error_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _fake_ffmpeg(tmp_path, monkeypatch, "echo 'bad input' >&2\nexit 3")

    with pytest.raises(RuntimeError, match="code 3: bad input"):
        await run_ffmpeg("-i", "x")


async def test_returns_stdout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _fake_ffmpeg(tmp_path, monkeypatch, "cat")

    assert await run_ffmpeg(stdin=b"pcm") == b"pcm"
