"""Lượt dọn file thứ hai, chạy một lúc sau khi xóa (app/domains/cleanup.py)."""

from typing import Any
from uuid import UUID

from app.domains.cleanup import FileOwner, remove_files


async def remove_deleted_files(
    ctx: dict[str, Any], owner: str, owner_id: str, user_id: str
) -> None:
    await remove_files(FileOwner(owner), UUID(owner_id), UUID(user_id))
