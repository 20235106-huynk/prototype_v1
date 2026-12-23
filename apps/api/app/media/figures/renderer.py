"""Điền số liệu vào mẫu TikZ rồi vẽ ra PNG. Chưa nối vào app."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

# Không import spec lúc chạy: spec → expression → module này, sẽ thành vòng import.
if TYPE_CHECKING:
    from app.media.figures.spec import Figure

# Tăng số này khi sửa mẫu hoặc nâng phiên bản gói vẽ, để hình cũ được vẽ lại.
RENDERER_VERSION = 1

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


def figure_file_name(figure: Figure) -> str:
    """Tên file là mã băm của thông số và RENDERER_VERSION."""
    data = {"version": RENDERER_VERSION, "figure": figure.model_dump(mode="json")}
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return f"{hashlib.sha256(encoded).hexdigest()}.png"


async def render_figure(figure: Figure) -> bytes:
    """Vẽ hình, trả PNG nền trắng đủ nét cho 1080p. Không vẽ được thì báo FigureError.

    1. Tính số liệu: functions.py, geometry.py hoặc physics.py.
    2. Điền số và nhãn đã thoát ký tự vào templates/<kind>.tex.
    3. Chạy Tectonic với `--only-cached --untrusted` ở tiến trình riêng, trong thư mục tạm,
       không có biến môi trường của ứng dụng, có giới hạn thời gian.
    4. Đổi PDF sang PNG bằng PyMuPDF.
    """
    raise NotImplementedError("PR-PIPE-11")
