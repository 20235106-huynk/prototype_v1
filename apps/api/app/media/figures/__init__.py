"""Hình khoa học vẽ từ thông số: AI điền thông số, code tính, TikZ vẽ (spec/04 mục 6)."""

from app.media.figures.renderer import FigureError, figure_file_name, render_figure
from app.media.figures.spec import Figure, FigureKind

__all__ = ["Figure", "FigureError", "FigureKind", "figure_file_name", "render_figure"]
