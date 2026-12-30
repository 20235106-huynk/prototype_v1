"""Cổng của gói môn: bản khai sai hoặc trùng tên phải bị chặn ngay lúc nạp."""

import pytest
from pydantic import ValidationError

from app.media.element_outline import ElementOutline
from app.media.slide_spec import KeyTakeawaysElement
from app.ports import (
    PORTS_VERSION,
    BlockModule,
    PackOption,
    SubjectManifest,
    SubjectModule,
)
from app.ports.registry import PortError, build_registry, installed, use_modules


def manifest(pack_id: str = "demo", **changes) -> SubjectManifest:
    data = {
        "id": pack_id,
        "name": "Môn thử",
        "version": 1,
        "ports_version": PORTS_VERSION,
        "teaching": {
            "description": "Môn dùng trong test",
            "framework": "Giải mẫu từng bước",
            "competencies": ["Lập luận"],
            "slide_rules": "Mở đầu rồi luyện tập.",
            "style_guidelines": "Câu ngắn.",
            "critic_rubric": ["Đúng tài liệu."],
            "preferred_layouts": ["title", "bullets"],
        },
        "lesson_types": [
            {
                "id": "new_lesson",
                "label": "Bài mới",
                "activities": [
                    {"id": "warm_up", "label": "Mở đầu", "role": "opening", "time_share": 0.2},
                    {"id": "learn", "label": "Kiến thức", "role": "knowledge", "time_share": 0.8},
                ],
            }
        ],
    }
    return SubjectManifest.model_validate(data | changes)


def block(name: str) -> BlockModule:
    return BlockModule(
        type=name,
        model=KeyTakeawaysElement,
        outline=lambda element: ElementOutline(kind=name, title="", lines=()),
        prompt_example={},
    )


def toggle(option_id: str, **changes) -> dict:
    return {"id": option_id, "label": "Tùy chọn", "kind": "toggle", "default": True} | changes


def test_installed_packs_fit_the_ports():
    assert installed().subjects.keys() == {m.manifest.id for m in installed().subjects.values()}


def test_registry_finds_packs_and_blocks_by_name():
    registry = build_registry(
        [SubjectModule(manifest("a"), blocks=(block("a.quote"),)), SubjectModule(manifest("b"))]
    )
    assert set(registry.subjects) == {"a", "b"}
    assert set(registry.blocks) == {"a.quote"}


@pytest.mark.parametrize(
    "modules",
    [
        [SubjectModule(manifest("a")), SubjectModule(manifest("a"))],
        [SubjectModule(manifest("a"), blocks=(block("quote"),))],
        [SubjectModule(manifest("a"), blocks=(block("b.quote"),))],
        [SubjectModule(manifest("a"), blocks=(block("a.quote"), block("a.quote")))],
        [SubjectModule(manifest("a", ports_version=PORTS_VERSION + 1))],
    ],
)
def test_registry_rejects_packs_that_do_not_fit(modules):
    with pytest.raises(PortError):
        build_registry(modules)


def test_use_modules_restores_the_previous_packs():
    before = installed()
    with use_modules(SubjectModule(manifest("a"))) as registry:
        assert installed() is registry
    assert installed() is before


@pytest.mark.parametrize(
    "changes",
    [
        {"options": [toggle("x", lesson_types=["khong_co"])]},
        {"options": [toggle("x"), toggle("x")]},
        {"options": [toggle(f"x{i}") for i in range(4)]},
        {"options": [toggle("x", default=None)]},
        {"truong_la": 1},
        {"lesson_types": []},
    ],
)
def test_bad_manifests_are_rejected(changes):
    with pytest.raises(ValidationError):
        manifest(**changes)


def test_option_values():
    number = PackOption(id="n", label="Số bài tập", kind="number", minimum=0, maximum=20)
    assert number.accepts(0) and number.accepts(20)
    assert not number.accepts(21) and not number.accepts(True) and not number.accepts("3")
    choice = PackOption.model_validate(
        {
            "id": "c",
            "label": "Lời giải mẫu",
            "kind": "single",
            "default": "steps",
            "choices": [
                {"value": "steps", "label": "Từng bước"},
                {"value": "hint", "label": "Gợi ý hướng"},
            ],
        }
    )
    assert choice.accepts("hint") and not choice.accepts("khac") and not choice.accepts(1)
