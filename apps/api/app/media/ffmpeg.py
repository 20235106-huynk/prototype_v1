"""Chạy ffmpeg trong tiến trình con."""

import asyncio


async def run_ffmpeg(*args: str, stdin: bytes | None = None) -> bytes:
    """Chạy ffmpeg và trả stdout. Lỗi thì RuntimeError kèm phần cuối của stderr.

    Bị hủy (giáo viên bấm Dừng, quá giờ, worker tắt) thì tắt luôn tiến trình, không để nó chạy tiếp.
    """
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        *args,
        stdin=asyncio.subprocess.DEVNULL if stdin is None else asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await proc.communicate(stdin)
    finally:
        if proc.returncode is None:
            proc.kill()
            # Không dùng wait(): stdout còn dữ liệu chưa đọc thì wait() chờ mãi.
            await proc.communicate()
    if proc.returncode != 0:
        tail = stderr.decode(errors="ignore")[-500:]
        raise RuntimeError(f"FFmpeg exited with code {proc.returncode}: {tail}")
    return stdout
