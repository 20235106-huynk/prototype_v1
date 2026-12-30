"""Danh sách gói môn đang cắm. Nơi duy nhất trong core biết tới `lecture_packs`."""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field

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
    return Registry(subjects, blocks)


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
