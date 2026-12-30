"""Gọi các cổng quy trình của gói môn một cách an toàn.

Gói chạy trong luồng riêng có giới hạn thời gian và chỉ nhận bản chép dữ liệu.
Lỗi, quá giờ hoặc trả sai kiểu đều ghi log (không ghi nội dung tài liệu) rồi trả mặc định.
"""

from __future__ import annotations

import asyncio
import logging
import traceback
from types import MappingProxyType
from typing import Any

from pydantic import BaseModel

from app.ports.contract import Issue, OptionValue, PackContext, PromptAddition, SubjectHooks
from app.ports.registry import installed

PORT_TIMEOUT_SEC = 5.0

_PROMPT_PORTS = frozenset({"before_outline", "chapter_prompt", "narration_prompt"})
_ISSUE_PORTS = frozenset({"after_outline", "after_chapter", "after_deck", "after_narration"})

logger = logging.getLogger(__name__)


def pack_context(lecture: Any) -> PackContext:
    """Chụp thông tin tiết dạy trước khi commit để cổng không chạm database."""
    raw_options = getattr(lecture, "pack_options", None) or {}
    options: dict[str, OptionValue] = {
        str(key): value
        for key, value in raw_options.items()
        if isinstance(value, (str, int, bool))
    }
    return PackContext(
        title=lecture.title or "",
        grade_level=lecture.grade_level or "",
        duration_minutes=lecture.duration_minutes if lecture.duration_minutes is not None else 45,
        objectives=tuple(lecture.objectives or ()),
        language=lecture.language or "vi",
        lesson_type_id=getattr(lecture, "lesson_type_id", None) or "",
        options=MappingProxyType(options),
    )


def _default_result(port: str) -> PromptAddition | list[Issue]:
    if port in _PROMPT_PORTS:
        return PromptAddition()
    if port in _ISSUE_PORTS:
        return []
    raise ValueError(f"Cổng không tồn tại: {port}")


def _valid_result(port: str, result: Any) -> bool:
    if port in _PROMPT_PORTS:
        return (
            isinstance(result, PromptAddition)
            and isinstance(result.text, str)
            and isinstance(result.warnings, tuple)
            and all(isinstance(item, str) for item in result.warnings)
        )
    if port in _ISSUE_PORTS:
        return isinstance(result, list) and all(
            isinstance(item, Issue)
            and isinstance(item.message, str)
            and (
                item.index is None
                or (isinstance(item.index, int) and not isinstance(item.index, bool))
            )
            for item in result
        )
    return False


def _clone_arg(value: Any) -> Any:
    """Chép sâu đối tượng pydantic để gói không sửa được dữ liệu của core."""
    if isinstance(value, BaseModel):
        return value.model_copy(deep=True)
    if isinstance(value, list):
        return [_clone_arg(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_clone_arg(item) for item in value)
    return value


async def run_port(pack_id: str, port: str, ctx: PackContext, *args: Any) -> Any:
    """Gọi một cổng quy trình của gói môn. Không có gói hoặc lỗi thì trả kết quả mặc định."""
    default = _default_result(port)
    module = installed().subjects.get(pack_id)
    if module is None:
        return default
    hook = getattr(module.hooks, port)
    # Gói không ghi đè cổng này thì trả luôn mặc định, khỏi tạo luồng và chép dữ liệu.
    if getattr(hook, "__func__", None) is getattr(SubjectHooks, port):
        return default
    cloned = tuple(_clone_arg(arg) for arg in args)
    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(hook, ctx, *cloned),
            timeout=PORT_TIMEOUT_SEC,
        )
    except TimeoutError:
        logger.warning("Cổng %s của gói %s quá giờ (%.1fs)", port, pack_id, PORT_TIMEOUT_SEC)
        return default
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        # Không ghi lời báo lỗi: nó có thể chép lại nội dung tài liệu.
        logger.warning(
            "Cổng %s của gói %s gặp lỗi %s\n%s",
            port,
            pack_id,
            type(exc).__name__,
            "".join(traceback.format_tb(exc.__traceback__)),
        )
        return default
    if not _valid_result(port, result):
        logger.warning(
            "Cổng %s của gói %s trả sai kiểu: %s",
            port,
            pack_id,
            type(result).__name__,
        )
        return default
    return result
