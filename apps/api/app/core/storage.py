from abc import ABC, abstractmethod
from functools import lru_cache
from pathlib import Path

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


def is_missing_key(error: ClientError) -> bool:
    """File chưa có, khác với kho đang lỗi hoặc từ chối.

    403 không tính là chưa có: AWS S3 trả 403 cho file không tồn tại khi khóa thiếu quyền
    ListBucket, nhưng cũng trả 403 khi file có thật mà không được đọc.
    """
    return error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404")


class StorageProvider(ABC):
    """Kho file. Kho công khai chứa hình và lời đọc; kho riêng tư chứa video và tài liệu gốc."""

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
    async def copy_key(self, source_key: str, target_key: str) -> str:
        """Chép file sang khóa mới, để bên dùng không mất file khi bản gốc bị xóa.

        Không có file gốc thì ném FileNotFoundError.
        """

    # TODO(PR-PIPE-09): Thêm delete_key(key) và delete_prefix(prefix).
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

    async def _sign(self, key: str, *, endpoint: str, expires_in: int) -> str:
        """Ký ngay trong tiến trình, không gọi mạng. Địa chỉ máy chủ nằm trong chữ ký."""
        options = self._client_kwargs() | {"endpoint_url": endpoint}
        config = Config(signature_version="s3v4")
        async with self._session.client(**options, config=config) as client:
            return await client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": key.lstrip("/")},
                ExpiresIn=expires_in,
            )

    async def get_signed_url(self, key: str) -> str:
        return await self._sign(
            key,
            endpoint=settings.S3_PUBLIC_ENDPOINT_URL or settings.S3_ENDPOINT_URL,
            expires_in=settings.SIGNED_URL_EXPIRE_SECONDS,
        )

    async def get_internal_url(self, key: str) -> str:
        # Trong Docker, S3_PUBLIC_URL là localhost nên renderer không mở được: ký theo địa chỉ nội bộ.
        return await self._sign(
            key, endpoint=settings.S3_ENDPOINT_URL, expires_in=INTERNAL_URL_EXPIRE_SECONDS
        )

    # TODO(PR-PIPE-09): Xóa theo lô (S3 delete_objects), trên cả hai bucket.
    def _public_url(self, key: str) -> str:
        clean_key = key.lstrip("/")
        base = settings.S3_PUBLIC_URL.rstrip("/")
        if settings.S3_PUBLIC_URL_INCLUDE_BUCKET:
            return f"{base}/{settings.S3_BUCKET_NAME}/{clean_key}"
        return f"{base}/{clean_key}"


# TODO(PR-PIPE-09): Xóa thư mục con an toàn, chặn đường dẫn có ".." thoát ra ngoài.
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
        target = self.root / clean_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return clean_key

    async def download_bytes(self, key: str) -> bytes:
        return (self.root / key.lstrip("/")).read_bytes()

    async def copy_key(self, source_key: str, target_key: str) -> str:
        return await self.upload_bytes(target_key, await self.download_bytes(source_key))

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
    """Kho công khai: hình và lời đọc của slide."""
    return _create_storage(private=False)


@lru_cache
def get_private_storage() -> StorageProvider:
    """Kho riêng tư: video và tài liệu gốc giáo viên tải lên."""
    return _create_storage(private=True)
