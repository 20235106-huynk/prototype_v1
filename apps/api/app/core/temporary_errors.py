"""Lỗi tạm thời của dịch vụ bên ngoài: gọi lại sau ít giây thì có thể được."""

import aiohttp
import httpx
from botocore import exceptions as s3
from openai import APIConnectionError, APIStatusError

TEMPORARY_STATUS_CODES = frozenset({429, 502, 503, 504})


class RemoteJobFailed(RuntimeError):
    """Dịch vụ GPU nhận job nhưng không làm xong."""


class RemoteJobTimedOut(RemoteJobFailed):
    """Dịch vụ GPU tự dừng job vì chạy quá giờ."""


# Mất kết nối, hoặc hết giờ chờ một lệnh gọi.
_CONNECTION_ERRORS = (
    TimeoutError,  # RunpodQueueClient chờ job quá lâu
    RemoteJobTimedOut,
    # httpx. Không lấy cả TransportError: nó gồm lỗi do mình như sai địa chỉ, sai giao thức.
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.RemoteProtocolError,
    httpx.ProxyError,
    # openai bọc mọi lỗi mạng, kể cả hết giờ và đứt giữa luồng chữ.
    APIConnectionError,
    # Kho file. Hai lớp đầu là các lỗi botocore tự coi là tạm thời; hai lớp sau là đứt giữa lúc
    # tải file, aiobotocore không bọc ClientPayloadError.
    s3.ConnectionError,
    s3.HTTPClientError,
    s3.IncompleteReadError,
    aiohttp.ClientPayloadError,
)


def _status_code(error: BaseException) -> int | None:
    match error:
        case APIStatusError():
            return error.status_code
        case httpx.HTTPStatusError():
            return error.response.status_code
        case s3.ClientError():
            return error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return None


def is_temporary(error: BaseException) -> bool:
    """Xét cả lỗi gốc của `raise ... from`: lượt xin LLM sửa JSON gặp mất mạng thì composer ném lại
    lỗi JSON, còn lỗi mạng nằm ở __cause__."""
    if isinstance(error, _CONNECTION_ERRORS) or _status_code(error) in TEMPORARY_STATUS_CODES:
        return True
    return error.__cause__ is not None and is_temporary(error.__cause__)
