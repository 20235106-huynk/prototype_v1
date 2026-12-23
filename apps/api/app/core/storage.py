from abc import ABC, abstractmethod
from pathlib import Path

import aioboto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import settings


class StorageProvider(ABC):
    @abstractmethod
    async def upload_bytes(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        ...

    @abstractmethod
    async def download_bytes(self, key: str) -> bytes:
        ...

    @abstractmethod
    async def copy_key(self, source_key: str, target_key: str) -> str:
        """Chép file sang khóa mới, để bên dùng không mất file khi bản gốc bị xóa.

        Không có file gốc thì ném FileNotFoundError.
        """

    # TODO(PR-FLOW-08): Thêm cách lấy URL có hạn cho file riêng tư (video, tài liệu gốc).
    # URL phải ký theo địa chỉ mà trình duyệt mở được, không phải địa chỉ nội bộ của Docker.
    # TODO(PR-PIPE-09): Thêm delete_key(key) và delete_prefix(prefix).
    @abstractmethod
    def get_public_url(self, key: str) -> str:
        ...

    async def get_internal_url(self, key: str) -> str:
        """URL để dịch vụ khác của hệ thống (renderer) tải file, không dùng cho trình duyệt."""
        return self.get_public_url(key)


class S3StorageProvider(StorageProvider):
    def __init__(self) -> None:
        self._session = aioboto3.Session()

    def _client_kwargs(self) -> dict[str, str]:
        return {
            "service_name": "s3",
            "endpoint_url": settings.S3_ENDPOINT_URL,
            "aws_access_key_id": settings.S3_ACCESS_KEY,
            "aws_secret_access_key": settings.S3_SECRET_KEY,
            "region_name": settings.S3_REGION,
        }

    # TODO(PR-FLOW-08): Tạo và kiểm tra cả bucket riêng tư.
    async def ensure_bucket(self) -> None:
        async with self._session.client(**self._client_kwargs()) as client:
            try:
                await client.head_bucket(Bucket=settings.S3_BUCKET_NAME)
            except ClientError:
                await client.create_bucket(Bucket=settings.S3_BUCKET_NAME)

    async def upload_bytes(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        clean_key = key.lstrip("/")
        async with self._session.client(**self._client_kwargs()) as client:
            await client.put_object(
                Bucket=settings.S3_BUCKET_NAME,
                Key=clean_key,
                Body=data,
                ContentType=content_type,
            )
        return clean_key

    async def download_bytes(self, key: str) -> bytes:
        clean_key = key.lstrip("/")
        async with self._session.client(**self._client_kwargs()) as client:
            response = await client.get_object(Bucket=settings.S3_BUCKET_NAME, Key=clean_key)
            return await response["Body"].read()

    async def copy_key(self, source_key: str, target_key: str) -> str:
        clean_key = target_key.lstrip("/")
        async with self._session.client(**self._client_kwargs()) as client:
            try:
                await client.copy_object(
                    Bucket=settings.S3_BUCKET_NAME,
                    Key=clean_key,
                    CopySource={"Bucket": settings.S3_BUCKET_NAME, "Key": source_key.lstrip("/")},
                )
            except ClientError as error:
                # Để bên gọi phân biệt mất file với kho file đang lỗi.
                if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                    raise FileNotFoundError(source_key) from error
                raise
        return clean_key

    async def get_internal_url(self, key: str) -> str:
        # Trong Docker, S3_PUBLIC_URL là localhost nên renderer không mở được: ký theo địa chỉ nội bộ.
        config = Config(signature_version="s3v4")
        async with self._session.client(**self._client_kwargs(), config=config) as client:
            return await client.generate_presigned_url(
                "get_object",
                Params={"Bucket": settings.S3_BUCKET_NAME, "Key": key.lstrip("/")},
                ExpiresIn=7200,
            )

    # TODO(PR-PIPE-09): Xóa theo lô (S3 delete_objects), trên cả hai bucket.
    def get_public_url(self, key: str) -> str:
        clean_key = key.lstrip("/")
        base = settings.S3_PUBLIC_URL.rstrip("/")
        if settings.S3_PUBLIC_URL_INCLUDE_BUCKET:
            return f"{base}/{settings.S3_BUCKET_NAME}/{clean_key}"
        return f"{base}/{clean_key}"


# TODO(PR-FLOW-08): /storage đang mở công khai cả thư mục; file riêng tư phải để chỗ khác.
# TODO(PR-PIPE-09): Xóa thư mục con an toàn, chặn đường dẫn có ".." thoát ra ngoài.
class LocalStorageProvider(StorageProvider):
    def __init__(self) -> None:
        self.root = Path(settings.LOCAL_STORAGE_DIR)
        self.root.mkdir(parents=True, exist_ok=True)

    async def upload_bytes(
        self, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        clean_key = key.lstrip("/")
        target = self.root / clean_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return clean_key

    async def download_bytes(self, key: str) -> bytes:
        return (self.root / key.lstrip("/")).read_bytes()

    async def copy_key(self, source_key: str, target_key: str) -> str:
        return await self.upload_bytes(target_key, await self.download_bytes(source_key))

    def get_public_url(self, key: str) -> str:
        return f"/storage/{key.lstrip('/')}"


_storage_provider: StorageProvider | None = None


def get_storage() -> StorageProvider:
    global _storage_provider
    if _storage_provider is None:
        if settings.STORAGE_BACKEND == "local":
            _storage_provider = LocalStorageProvider()
        else:
            _storage_provider = S3StorageProvider()
    return _storage_provider
