"""Điền số liệu vào mẫu TikZ, chạy Tectonic rồi đổi ra PNG. Chưa nối vào app."""

from __future__ import annotations

import asyncio
import hashlib
import importlib
import json
import logging
import os
import shutil
import signal
import tempfile
import threading
import weakref
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import jinja2

# Không import spec lúc chạy: spec → expression → module này, sẽ thành vòng import.
if TYPE_CHECKING:
    from app.media.figures.spec import Figure

# Tăng số này khi sửa mẫu hoặc nâng phiên bản gói vẽ, để hình cũ được vẽ lại.
RENDERER_VERSION = 1

TEMPLATE_DIR = Path(__file__).parent / "templates"
RENDER_TIMEOUT_SECONDS = 30
# Lần nạp bộ nhớ đệm đầu tiên phải tải hàng chục MB gói LaTeX.
DOWNLOAD_TIMEOUT_SECONDS = 900
# Giới hạn chung cho cả SymPy lẫn Tectonic, để nhiều giáo viên cùng vẽ không làm cạn máy chủ.
MAX_CONCURRENT_RENDERS = 2
_PNG_PIXELS = 1600
_FAILED = "Không vẽ được hình này, hãy kiểm tra lại thông số."

# Loại hình → (module, hàm) trả dữ liệu cho templates/<kind>.tex. Import trong hàm vì các
# module đó import lại file này.
_BUILDERS = {
    "function_graph": ("app.media.figures.drawing", "graph_context"),
    "variation_table": ("app.media.figures.drawing", "table_context"),
    "geometry_2d": ("app.media.figures.geometry_drawing", "plane_context"),
    "solid_geometry": ("app.media.figures.geometry_drawing", "solid_context"),
    "data_chart": ("app.media.figures.geometry_drawing", "chart_context"),
    "force_diagram": ("app.media.figures.physics_drawing", "force_context"),
    "lens_ray": ("app.media.figures.physics_drawing", "lens_context"),
    "circuit": ("app.media.figures.physics_drawing", "circuit_context"),
    "molecule": ("app.media.figures.chemistry", "molecule_context"),
    "periodic_table": ("app.media.figures.chemistry", "periodic_context"),
}

logger = logging.getLogger(__name__)

_LATEX_ESCAPES = str.maketrans(
    {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "$": r"\$",
        "&": r"\&",
        "#": r"\#",
        "_": r"\_",
        "%": r"\%",
        "^": r"\textasciicircum{}",
        "~": r"\textasciitilde{}",
    }
)


class FigureError(ValueError):
    """Thông số không vẽ được. Câu báo lỗi hiện thẳng cho giáo viên."""


def escape_latex(text: str) -> str:
    r"""Thoát mọi ký tự đặc biệt của LaTeX. Bắt buộc với mọi nhãn (`\input` đọc được file)."""
    return " ".join(text.split()).translate(_LATEX_ESCAPES)


class Tex(str):
    """Mã LaTeX do dự án hoặc SymPy sinh ra, được chèn nguyên vào mẫu."""


def _finalize(value: Any) -> str:
    """Chạy cho mọi `<< >>`: chuỗi thường luôn bị thoát ký tự, mẫu không cần nhớ gọi."""
    if isinstance(value, Tex):
        return value
    if isinstance(value, float):
        return f"{value:.4f}"  # TeX không đọc được dạng 1e-05
    if isinstance(value, int):
        return str(value)
    return escape_latex(str(value))


@lru_cache
def template_environment() -> jinja2.Environment:
    # Dấu riêng vì {{ }}, {% và # đều là cú pháp LaTeX.
    return jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        variable_start_string="<<",
        variable_end_string=">>",
        block_start_string="<%",
        block_end_string="%>",
        comment_start_string="<#",
        comment_end_string="#>",
        undefined=jinja2.StrictUndefined,
        finalize=_finalize,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def figure_file_name(figure: Figure) -> str:
    """Tên file là mã băm của thông số và RENDERER_VERSION."""
    data = {"version": RENDERER_VERSION, "figure": figure.model_dump(mode="json")}
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return f"{hashlib.sha256(encoded).hexdigest()}.png"


def build_tex(figure: Figure) -> str:
    """Tính số liệu rồi điền vào mẫu. Chặn luồng gọi (SymPy)."""
    if figure.kind not in _BUILDERS:
        raise FigureError("Chưa vẽ được loại hình này.")
    module, function = _BUILDERS[figure.kind]
    context = getattr(importlib.import_module(module), function)(figure)
    return template_environment().get_template(f"{figure.kind}.tex").render(context)


async def compile_tex(source: str, *, only_cached: bool = True) -> bytes:
    """Chạy Tectonic trong thư mục tạm, không biến môi trường của ứng dụng, trả PDF."""
    from app.core.config import settings  # tiến trình con SymPy không cần đọc cấu hình

    binary = shutil.which(settings.TECTONIC_BIN)
    if binary is None:
        raise FigureError("Máy chủ chưa cài công cụ vẽ hình (Tectonic).")
    with tempfile.TemporaryDirectory(prefix="figure-") as folder:
        work = Path(folder)
        (work / "figure.tex").write_text(source, encoding="utf-8")
        options = ["--untrusted", *(["--only-cached"] if only_cached else [])]
        process = await asyncio.create_subprocess_exec(
            os.path.abspath(binary),
            *options,
            "figure.tex",
            cwd=work,
            env={"TECTONIC_CACHE_DIR": os.path.abspath(settings.TECTONIC_CACHE_DIR)},
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
        limit = RENDER_TIMEOUT_SECONDS if only_cached else DOWNLOAD_TIMEOUT_SECONDS
        try:
            _, errors = await asyncio.wait_for(process.communicate(), limit)
        except TimeoutError as error:
            raise FigureError("Vẽ hình quá lâu, hãy dùng thông số đơn giản hơn.") from error
        finally:
            # Cả khi quá giờ lẫn khi bị hủy: giết cả nhóm trước khi xóa thư mục tạm.
            if process.returncode is None:
                os.killpg(process.pid, signal.SIGKILL)
                await process.wait()
        if process.returncode != 0:
            logger.warning("Tectonic lỗi: %s", errors.decode(errors="replace")[-2000:])
            raise FigureError(_FAILED)
        return (work / "figure.pdf").read_bytes()


_fitz_lock = threading.Lock()  # PyMuPDF không an toàn khi nhiều thread cùng gọi


def pdf_to_png(pdf: bytes) -> bytes:
    """Cạnh dài 1600px, nền trắng. Lề do mẫu _base.tex chừa."""
    import pymupdf

    with _fitz_lock, pymupdf.open(stream=pdf, filetype="pdf") as document:
        page = document[0]
        zoom = _PNG_PIXELS / max(page.rect.width, page.rect.height)
        return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes("png")


# Semaphore gắn với một event loop, nên mỗi loop giữ một cái (test chạy nhiều loop).
_slots: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()


def _slot() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    if loop not in _slots:
        _slots[loop] = asyncio.Semaphore(MAX_CONCURRENT_RENDERS)
    return _slots[loop]


async def _in_thread(function: Callable, argument: Any) -> Any:
    """Bị hủy vẫn đợi thread xong, để không trả chỗ khi SymPy còn đang chạy."""
    work = asyncio.ensure_future(asyncio.to_thread(function, argument))
    try:
        return await asyncio.shield(work)
    except asyncio.CancelledError:
        await asyncio.wait([work])
        if not work.cancelled():
            work.exception()  # đã hủy thì lỗi của thread không còn ai cần
        raise


async def render_figure(figure: Figure, *, only_cached: bool = True) -> bytes:
    """Vẽ hình, trả PNG nền trắng đủ nét cho 1080p. Không vẽ được thì báo FigureError.

    `only_cached=False` chỉ dùng để nạp bộ nhớ đệm của Tectonic (samples.py).
    """
    async with _slot():
        source = await _in_thread(build_tex, figure)
        pdf = await compile_tex(source, only_cached=only_cached)
        return await _in_thread(pdf_to_png, pdf)
