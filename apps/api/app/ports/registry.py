"""Danh sách gói môn đang cắm. Nơi duy nhất trong core biết tới `lecture_packs`."""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import get_args

from app.ports.contract import PORTS_VERSION, BlockModule, SubjectModule


class PortError(ValueError):
    """Gói môn không khớp cổng. Báo ngay lúc khởi động, không đợi tới khi soạn bài."""


@dataclass(frozen=True)
class Registry:
    subjects: Mapping[str, SubjectModule] = field(default_factory=dict)
    blocks: Mapping[str, BlockModule] = field(default_factory=dict)


def build_registry(modules: Sequence[SubjectModule]) -> Registry:
    subjects: dict[str, SubjectModule] = {}
    blocks: dict[str, BlockModule] = {}
    for module in modules:
        pack_id = module.manifest.id
        if module.manifest.ports_version != PORTS_VERSION:
            raise PortError(
                f"Gói {pack_id} viết cho cổng phiên bản {module.manifest.ports_version}, "
                f"core đang dùng {PORTS_VERSION}."
            )
        if pack_id in subjects:
            raise PortError(f"Hai gói cùng mã {pack_id}.")
        subjects[pack_id] = module
        for block in module.blocks:
            if not block.type.startswith(f"{pack_id}."):
                raise PortError(f"Khối {block.type} phải có tên bắt đầu bằng '{pack_id}.'.")
            if block.type in blocks:
                raise PortError(f"Hai khối cùng tên {block.type}.")
            blocks[block.type] = block

    _validate_teaching(subjects, blocks)
    return Registry(subjects, blocks)


def _validate_teaching(
    subjects: Mapping[str, SubjectModule], blocks: Mapping[str, BlockModule]
) -> None:
    if not subjects:
        return
    # Import trong hàm để tránh vòng lặp với slide_spec (đọc khối từ registry).
    from app.media.figures import FigureKind
    from app.media.slide_spec import (
        SLIDE_ELEMENT_MODELS,
        BackgroundMotif,
        SlideLayout,
        SlideThemeName,
    )

    allowed_elements = set(SLIDE_ELEMENT_MODELS) | set(blocks)
    allowed_figures = set(get_args(FigureKind))
    allowed_layouts = set(get_args(SlideLayout))
    allowed_themes = set(get_args(SlideThemeName))
    allowed_motifs = set(get_args(BackgroundMotif))

    for pack_id, module in subjects.items():
        teaching = module.manifest.teaching
        if unknown := sorted(set(teaching.preferred_elements) - allowed_elements):
            raise PortError(f"Gói {pack_id} dùng khối không tồn tại: {', '.join(unknown)}.")
        if unknown := sorted(set(teaching.figure_kinds) - allowed_figures):
            raise PortError(f"Gói {pack_id} dùng loại hình không tồn tại: {', '.join(unknown)}.")
        if unknown := sorted(set(teaching.preferred_layouts) - allowed_layouts):
            raise PortError(f"Gói {pack_id} dùng bố cục không tồn tại: {', '.join(unknown)}.")
        if teaching.default_theme not in allowed_themes:
            raise PortError(f"Gói {pack_id} dùng bảng màu không tồn tại: {teaching.default_theme}.")
        if teaching.background_motif not in allowed_motifs:
            raise PortError(
                f"Gói {pack_id} dùng họa tiết nền không tồn tại: {teaching.background_motif}."
            )


_current: Registry | None = None


def installed() -> Registry:
    """Các gói đang cắm. Nạp ở lần gọi đầu, vì gói môn import ngược lại các kiểu của core."""
    global _current
    if _current is None:
        from lecture_packs import MODULES

        _current = build_registry(MODULES)
    return _current


@contextmanager
def use_modules(*modules: SubjectModule) -> Iterator[Registry]:
    """Thay các gói đang cắm, dùng trong test."""
    global _current
    previous = _current
    _current = build_registry(modules)
    try:
        yield _current
    finally:
        _current = previous
