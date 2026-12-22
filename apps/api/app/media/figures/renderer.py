"""Điền số liệu vào mẫu TikZ rồi vẽ ra PNG. Chưa nối vào app."""

from app.media.figures.spec import Figure

# Tăng số này khi sửa mẫu hoặc nâng phiên bản gói vẽ, để hình cũ được vẽ lại.
RENDERER_VERSION = 1


class FigureError(ValueError):
    """Thông số không vẽ được. Câu báo lỗi hiện thẳng cho giáo viên."""


def escape_latex(text: str) -> str:
    r"""Thoát mọi ký tự đặc biệt của LaTeX. Bắt buộc với mọi nhãn: `\input` đọc được file máy chủ."""
    raise NotImplementedError("PR-PIPE-11")


def figure_file_name(figure: Figure) -> str:
    """Tên file là mã băm của thông số và RENDERER_VERSION."""
    raise NotImplementedError("PR-PIPE-11")


async def render_figure(figure: Figure) -> bytes:
    """Vẽ hình, trả PNG nền trắng đủ nét cho 1080p. Không vẽ được thì báo FigureError.

    1. Tính số liệu: functions.py, geometry.py hoặc physics.py.
    2. Điền số và nhãn đã thoát ký tự vào templates/<kind>.tex.
    3. Chạy Tectonic với `--only-cached --untrusted` ở tiến trình riêng, trong thư mục tạm,
       không có biến môi trường của ứng dụng, có giới hạn thời gian.
    4. Đổi PDF sang PNG bằng PyMuPDF.
    """
    raise NotImplementedError("PR-PIPE-11")
