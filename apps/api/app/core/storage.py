import asyncio
import os
import shutil
from abc import ABC, abstractmethod
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path
from typing import Any

import aioboto3
from aiobotocore.session import get_session
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import settings
from app.core.security import create_file_token

# Hạn của URL cho renderer, dài hơn một lần dựng video.
INTERNAL_URL_EXPIRE_SECONDS = 7200

# Mặc định của botocore là chờ 60 giây mỗi lần gọi và thử tới 5 lần, quá lâu khi API đang chờ.
# read_timeout chỉ tính lúc chờ máy chủ gửi dữ liệu, không tính lúc đang gửi file lên, nên video
# lớn tải lên chậm không bị cắt.
S3_CONFIG = Config(
    connect_timeout=5,
    read_timeout=30,
    retries={"mode": "standard", "total_max_attempts": 3},
)


# Giới hạn của S3 cho mỗi lần gọi delete_objects.
MAX_KEYS_PER_DELETE = 1000


class FilesNotDeletedError(Exception):
    """Có file chưa xóa được. Nội dung lỗi ghi rõ từng khóa để dọn sau."""


def _check_deletable(path: str) -> None:
    """Chặn đường dẫn trống, tuyệt đối hoặc có "..", và thư mục gốc chung của mọi người.

    Mọi file đều nằm sâu ít nhất hai cấp (lectures/<id>/...), nên đường dẫn một cấp như "lectures/"
    chắc chắn là gọi nhầm.
    """
    parts = path.removesuffix("/").split("/")
    if len(parts) < 2 or "\\" in path or any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"Đường dẫn không được phép xóa: {path!r}")


def is_missing_key(error: ClientError) -> bool:
    """File chưa có, khác với kho đang lỗi hoặc từ chối.

    403 không tính là chưa có: AWS S3 trả 403 cho file không tồn tại khi khóa thiếu quyền
    ListBucket, nhưng cũng trả 403 khi file có thật mà không được đọc.
    """
    return error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404")


class StorageProvider(ABC):
    """Kho file. Dữ liệu bài giảng và học liệu nằm ở kho riêng tư; kho công khai chỉ còn để dọn file cũ."""

    def __init__(self, *, private: bool = False) -> None:
        self.private = private

    @abstractmethod
    async def upload_bytes(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        ...

    @abstractmethod
    async def download_bytes(self, key: str) -> bytes:
        ...

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Kiểm tra khóa đã tồn tại trong kho chưa. Kho lỗi thì ném ngoại lệ."""

    @abstractmethod
    async def copy_key(self, source_key: str, target_key: str) -> str:
        """Chép file sang khóa mới, để bên dùng không mất file khi bản gốc bị xóa.

        Không có file gốc thì ném FileNotFoundError.
        """

    async def delete_key(self, key: str) -> None:
        """Xóa một file. File không có sẵn thì coi như đã xóa."""
        _check_deletable(key)
        if key.endswith("/"):
            raise ValueError(f"Đây là thư mục, không phải file: {key!r}")
        await self._delete_key(key)

    async def delete_prefix(self, prefix: str) -> None:
        """Xóa mọi file trong một thư mục. Không lấy lại được.

        `prefix` phải kết thúc bằng "/", nếu không lectures/1 sẽ khớp cả lectures/10. Còn file
        chưa xóa được thì ném FilesNotDeletedError; thư mục không có sẵn thì thôi.
        """
        _check_deletable(prefix)
        if not prefix.endswith("/"):
            raise ValueError(f"Thư mục cần xóa phải kết thúc bằng '/': {prefix!r}")
        await self._delete_prefix(prefix)

    @abstractmethod
    async def _delete_key(self, key: str) -> None:
        ...

    @abstractmethod
    async def _delete_prefix(self, prefix: str) -> None:
        ...

    def get_public_url(self, key: str) -> str:
        """URL cố định, ai cũng mở được. Kho riêng tư không có URL này."""
        if self.private:
            raise ValueError("File riêng tư chỉ mở được bằng URL có hạn.")
        return self._public_url(key)

    @abstractmethod
    def _public_url(self, key: str) -> str:
        ...

    @abstractmethod
    async def get_signed_url(self, key: str) -> str:
        """URL có hạn để trình duyệt mở file trong kho riêng tư.

        Không thu hồi được: ai có URL đều mở được cho tới khi hết SIGNED_URL_EXPIRE_SECONDS.
        """

    async def get_signed_urls(self, keys: Iterable[str]) -> dict[str, str]:
        """URL có hạn cho nhiều khóa cùng lúc. Danh sách rỗng trả {}."""
        return {key: await self.get_signed_url(key) for key in dict.fromkeys(keys)}

    @abstractmethod
    async def get_internal_url(self, key: str) -> str:
        """URL để dịch vụ khác của hệ thống (renderer) tải file, không dùng cho trình duyệt."""


class S3StorageProvider(StorageProvider):
    def __init__(self, *, private: bool = False) -> None:
        super().__init__(private=private)
        self.bucket = settings.S3_PRIVATE_BUCKET_NAME if private else settings.S3_BUCKET_NAME
        session = get_session()
        session.set_default_client_config(S3_CONFIG)
        self._session = aioboto3.Session(botocore_session=session)

    def _client_kwargs(self) -> dict[str, str]:
        return {
            "service_name": "s3",
            "endpoint_url": settings.S3_ENDPOINT_URL,
            "aws_access_key_id": settings.S3_ACCESS_KEY,
            "aws_secret_access_key": settings.S3_SECRET_KEY,
            "region_name": settings.S3_REGION,
        }

    async def upload_bytes(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        clean_key = key.lstrip("/")
        async with self._session.client(**self._client_kwargs()) as client:
            await client.put_object(
                Bucket=self.bucket,
                Key=clean_key,
                Body=data,
                ContentType=content_type,
            )
        return clean_key

    async def download_bytes(self, key: str) -> bytes:
        clean_key = key.lstrip("/")
        async with self._session.client(**self._client_kwargs()) as client:
            response = await client.get_object(Bucket=self.bucket, Key=clean_key)
            return await response["Body"].read()

    async def exists(self, key: str) -> bool:
        clean_key = key.lstrip("/")
        async with self._session.client(**self._client_kwargs()) as client:
            try:
                await client.head_object(Bucket=self.bucket, Key=clean_key)
            except ClientError as error:
                if is_missing_key(error):
                    return False
                raise
        return True

    async def copy_key(self, source_key: str, target_key: str) -> str:
        clean_key = target_key.lstrip("/")
        async with self._session.client(**self._client_kwargs()) as client:
            try:
                await client.copy_object(
                    Bucket=self.bucket,
                    Key=clean_key,
                    CopySource={"Bucket": self.bucket, "Key": source_key.lstrip("/")},
                )
            except ClientError as error:
                # Để bên gọi phân biệt mất file với kho file đang lỗi.
                if is_missing_key(error):
                    raise FileNotFoundError(source_key) from error
                raise
        return clean_key

    async def _sign_many(
        self, keys: Iterable[str], *, endpoint: str, expires_in: int
    ) -> dict[str, str]:
        """Ký ngay trong tiến trình, không gọi mạng. Địa chỉ máy chủ nằm trong chữ ký."""
        unique = list(dict.fromkeys(keys))
        if not unique:
            return {}
        options = self._client_kwargs() | {"endpoint_url": endpoint}
        config = Config(signature_version="s3v4")
        async with self._session.client(**options, config=config) as client:
            return {
                key: await client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": self.bucket, "Key": key.lstrip("/")},
                    ExpiresIn=expires_in,
                )
                for key in unique
            }

    async def get_signed_url(self, key: str) -> str:
        urls = await self.get_signed_urls([key])
        return urls[key]

    async def get_signed_urls(self, keys: Iterable[str]) -> dict[str, str]:
        return await self._sign_many(
            keys,
            endpoint=settings.S3_PUBLIC_ENDPOINT_URL or settings.S3_ENDPOINT_URL,
            expires_in=settings.SIGNED_URL_EXPIRE_SECONDS,
        )

    async def get_internal_url(self, key: str) -> str:
        # Trong Docker, S3_PUBLIC_URL là localhost nên renderer không mở được: ký theo địa chỉ nội bộ.
        urls = await self._sign_many(
            [key], endpoint=settings.S3_ENDPOINT_URL, expires_in=INTERNAL_URL_EXPIRE_SECONDS
        )
        return urls[key]

    async def _delete_key(self, key: str) -> None:
        async with self._session.client(**self._client_kwargs()) as client:
            await client.delete_object(Bucket=self.bucket, Key=key)

    async def _delete_prefix(self, prefix: str) -> None:
        async with self._session.client(**self._client_kwargs()) as client:
            keys = await self._list_keys(client, prefix)
            failed: list[str] = []
            for start in range(0, len(keys), MAX_KEYS_PER_DELETE):
                batch = keys[start : start + MAX_KEYS_PER_DELETE]
                response = await client.delete_objects(
                    Bucket=self.bucket,
                    Delete={"Objects": [{"Key": key} for key in batch], "Quiet": True},
                )
                # Từng file lỗi vẫn trả HTTP 200, phải tự đọc danh sách lỗi.
                failed += [f"{e.get('Key')} ({e.get('Code')})" for e in response.get("Errors", [])]
        if failed:
            raise FilesNotDeletedError(", ".join(failed))

    async def _list_keys(self, client: Any, prefix: str) -> list[str]:
        """Liệt kê hết rồi mới xóa. Mỗi trang có tối đa 1000 khóa."""
        keys: list[str] = []
        page_options: dict[str, str] = {}
        while True:
            page = await client.list_objects_v2(Bucket=self.bucket, Prefix=prefix, **page_options)
            keys += [item["Key"] for item in page.get("Contents", [])]
            if not page.get("IsTruncated"):
                break
            page_options = {"ContinuationToken": page["NextContinuationToken"]}
        # Phòng khi máy chủ tương thích S3 bỏ qua Prefix: thà không xóa còn hơn xóa nhầm.
        if any(not key.startswith(prefix) for key in keys):
            raise RuntimeError(f"Kho trả về file nằm ngoài {prefix!r}, không xóa gì.")
        return keys

    def _public_url(self, key: str) -> str:
        clean_key = key.lstrip("/")
        base = settings.S3_PUBLIC_URL.rstrip("/")
        if settings.S3_PUBLIC_URL_INCLUDE_BUCKET:
            return f"{base}/{settings.S3_BUCKET_NAME}/{clean_key}"
        return f"{base}/{clean_key}"


class LocalStorageProvider(StorageProvider):
    def __init__(self, *, private: bool = False) -> None:
        super().__init__(private=private)
        public_root = Path(settings.LOCAL_STORAGE_DIR)
        self.root = Path(settings.LOCAL_PRIVATE_STORAGE_DIR) if private else public_root
        # Cả thư mục công khai được mở ở /storage (main.py).
        if private and self.root.resolve().is_relative_to(public_root.resolve()):
            raise ValueError("LOCAL_PRIVATE_STORAGE_DIR phải nằm ngoài LOCAL_STORAGE_DIR.")
        self.root.mkdir(parents=True, exist_ok=True)

    async def upload_bytes(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        clean_key = key.lstrip("/")
        target = self._inside_root(clean_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return clean_key

    async def download_bytes(self, key: str) -> bytes:
        return self._inside_root(key.lstrip("/")).read_bytes()

    async def exists(self, key: str) -> bool:
        return self._inside_root(key.lstrip("/")).is_file()

    async def copy_key(self, source_key: str, target_key: str) -> str:
        return await self.upload_bytes(target_key, await self.download_bytes(source_key))

    def _inside_root(self, key: str) -> Path:
        root = os.path.abspath(self.root)
        path = os.path.abspath(os.path.join(root, key))
        if not path.startswith(os.path.join(root, "")):
            raise ValueError(f"Đường dẫn nằm ngoài kho file: {key!r}")
        # Liên kết tượng trưng cũng không được dẫn ra ngoài kho.
        if not Path(path).resolve().is_relative_to(self.root.resolve()):
            raise ValueError(f"Đường dẫn nằm ngoài kho file: {key!r}")
        return Path(path)

    async def _delete_key(self, key: str) -> None:
        self._inside_root(key).unlink(missing_ok=True)

    async def _delete_prefix(self, prefix: str) -> None:
        folder = self._inside_root(prefix)
        if not folder.exists():
            return
        failed: list[str] = []
        await asyncio.to_thread(
            shutil.rmtree, folder, onexc=lambda _, path, error: failed.append(f"{path} ({error})")
        )
        if failed:
            raise FilesNotDeletedError(", ".join(failed))

    def _public_url(self, key: str) -> str:
        return f"/storage/{key.lstrip('/')}"

    async def get_signed_url(self, key: str) -> str:
        return f"{settings.API_V1_PREFIX}/files/{create_file_token(key.lstrip('/'))}"

    async def get_internal_url(self, key: str) -> str:
        return await self.get_signed_url(key) if self.private else self.get_public_url(key)


def _create_storage(*, private: bool) -> StorageProvider:
    if settings.STORAGE_BACKEND == "local":
        return LocalStorageProvider(private=private)
    return S3StorageProvider(private=private)


@lru_cache
def get_storage() -> StorageProvider:
    """Kho công khai (file cũ trước khi chuyển sang kho riêng tư)."""
    return _create_storage(private=False)


@lru_cache
def get_private_storage() -> StorageProvider:
    """Kho riêng tư: tài liệu gốc, hình, lời đọc và video của bài giảng."""
    return _create_storage(private=True)
