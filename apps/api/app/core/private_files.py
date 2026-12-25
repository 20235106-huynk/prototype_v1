"""Mở file riêng tư bằng URL có hạn khi STORAGE_BACKEND=local. Dùng S3 thì S3 tự làm việc này."""

from pathlib import Path

import jwt
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.security import decode_token

router = APIRouter(tags=["Private files"])


@router.get("/files/{token}", response_class=FileResponse)
async def open_private_file(token: str) -> FileResponse:
    """Công khai, nhưng phải có vé do get_signed_url cấp. Hỗ trợ Range để tua video."""
    try:
        payload = decode_token(token)
    except jwt.InvalidTokenError:
        payload = {}
    if payload.get("type") != "file":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Đường dẫn đã hết hạn hoặc không đúng."
        )
    path = Path(settings.LOCAL_PRIVATE_STORAGE_DIR) / payload["key"]
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy file.")
    return FileResponse(path, headers={"Cache-Control": "private"})
