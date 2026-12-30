import asyncio
import ipaddress
import logging
import random
import ssl
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.core.temporary_errors import RemoteJobFailed, is_temporary

logger = logging.getLogger(__name__)

CONSOLE_URL = "https://console.vast.ai"
ROUTER_URL = "https://run.vast.ai"
WORKER_ROUTE = "/run"
# Mỗi việc tính như nhau, giống mức mặc định PyWorker dùng khi đo tốc độ máy.
COST = 100
# Chờ lâu nhất giữa hai lần hỏi máy: máy vừa dậy là biết sớm.
MAX_RETRY_DELAY_SEC = 5.0
# Bộ chia việc giữ chỗ trong hàng đợi chừng này giây kể từ lần hỏi cuối.
ROUTE_KEEP_SEC = 60.0

# Khóa riêng của từng endpoint, tra một lần rồi nhớ: (khóa tài khoản, tên endpoint) -> khóa.
_endpoint_keys: dict[tuple[str, str], str] = {}
_worker_ssl: ssl.SSLContext | None = None


async def _worker_ssl_context(client: httpx.AsyncClient) -> ssl.SSLContext:
    """Chứng chỉ của worker do Vast tự ký, nên phải tin thêm chứng chỉ gốc của họ."""
    global _worker_ssl
    if _worker_ssl is None:
        response = await client.get(f"{CONSOLE_URL}/static/jvastai_root.cer")
        response.raise_for_status()
        context = ssl.create_default_context(cadata=response.text)
        # Chứng chỉ gốc này thiếu một cờ mà chế độ nghiêm ngặt đòi (SDK của Vast cũng tắt như vậy).
        # Chữ ký và địa chỉ máy vẫn được kiểm tra.
        context.verify_flags &= ~ssl.VERIFY_X509_STRICT
        _worker_ssl = context
    return _worker_ssl


def _checked_worker_url(url: str) -> str:
    """Bài của giáo viên chỉ được gửi qua HTTPS tới một máy trên internet, không vào mạng nội bộ."""
    parts = urlsplit(url)
    try:
        public = ipaddress.ip_address(parts.hostname or "").is_global
    except ValueError:
        public = False
    if parts.scheme != "https" or not public:
        raise RemoteJobFailed(f"Refusing Vast worker address {url!r}.")
    return url.rstrip("/")


class VastClient:
    """Gửi một việc tới endpoint Vast.ai Serverless và chờ kết quả.

    Bộ chia việc của Vast chỉ cho biết máy nào đang rảnh, đầu vào được gửi thẳng tới máy đó. Mất kết
    nối giữa chừng thì xin máy khác: các việc ở đây làm lại vẫn ra một kết quả.
    """

    def __init__(self, endpoint: str, api_key: str) -> None:
        self.endpoint = endpoint
        self.api_key = api_key

    async def run_and_wait(
        self, payload: dict[str, Any], *, timeout_sec: float = 600.0
    ) -> dict[str, Any]:
        """`timeout_sec` gồm cả lúc chờ máy khởi động. Bỏ chờ thì kết nối đóng, worker tự bỏ việc."""
        try:
            async with asyncio.timeout(timeout_sec), httpx.AsyncClient(timeout=30.0) as client:
                return await self._run(client, payload)
        except TimeoutError as error:
            raise TimeoutError(
                f"Vast endpoint {self.endpoint} did not finish within {timeout_sec}s."
            ) from error

    async def _run(self, client: httpx.AsyncClient, payload: dict[str, Any]) -> dict[str, Any]:
        failures = 0
        while True:
            try:
                assignment = await self._wait_for_worker(client)
                return await self._send(client, assignment, payload)
            except httpx.HTTPError as error:
                if not is_temporary(error):
                    raise
                failures += 1
                logger.warning("Vast endpoint %s: %r, asking again", self.endpoint, error)
                await _pause(failures)

    async def _wait_for_worker(self, client: httpx.AsyncClient) -> dict[str, Any]:
        """Hỏi tới khi có máy nhận. `request_idx` giữ chỗ trong hàng đợi giữa các lần hỏi."""
        key = await self._endpoint_key(client)
        request_idx = 0
        attempt = 0
        while True:
            response = await client.post(
                f"{ROUTER_URL}/route/",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "endpoint": self.endpoint,
                    "api_key": key,
                    "cost": COST,
                    "request_idx": request_idx,
                    "replay_timeout": ROUTE_KEEP_SEC,
                },
            )
            if response.status_code in (401, 403, 404):
                _endpoint_keys.pop((self.api_key, self.endpoint), None)  # endpoint đã tạo lại
            response.raise_for_status()
            answer = response.json()
            if answer.get("url"):
                return answer
            request_idx = answer.get("request_idx") or request_idx
            attempt += 1
            await _pause(attempt)

    async def _endpoint_key(self, client: httpx.AsyncClient) -> str:
        cache_key = (self.api_key, self.endpoint)
        if cache_key not in _endpoint_keys:
            response = await client.get(
                f"{CONSOLE_URL}/api/v0/endptjobs/",
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()
            for row in response.json().get("results", []):
                _endpoint_keys[self.api_key, row["endpoint_name"]] = row["api_key"]
        if cache_key not in _endpoint_keys:
            raise RuntimeError(f"Vast endpoint {self.endpoint!r} does not exist.")
        return _endpoint_keys[cache_key]

    async def _send(
        self, client: httpx.AsyncClient, assignment: dict[str, Any], payload: dict[str, Any]
    ) -> dict[str, Any]:
        url = _checked_worker_url(assignment["url"])
        context = await _worker_ssl_context(client)
        # Không đặt hạn đọc: hạn chung ở run_and_wait đã gồm cả lúc việc xếp hàng trong worker.
        timeout = httpx.Timeout(10.0, read=None)
        async with httpx.AsyncClient(verify=context, timeout=timeout) as worker:
            response = await worker.post(
                f"{url}{WORKER_ROUTE}",
                json={"auth_data": assignment, "session_id": None, "payload": payload},
            )
        if response.status_code == 500:
            raise RemoteJobFailed(f"Vast worker of {self.endpoint} could not do the job.")
        response.raise_for_status()
        output = response.json().get("result")
        if not isinstance(output, dict):
            raise RemoteJobFailed(f"Vast worker of {self.endpoint} returned no result.")
        if "error" in output:
            raise RemoteJobFailed(f"Vast worker of {self.endpoint}: {output['error']}")
        return output


async def _pause(attempt: int) -> None:
    """Giãn dần, cộng một khoảng ngẫu nhiên để nhiều việc không hỏi lại cùng lúc."""
    delay = min(2.0 ** min(attempt - 1, 10), MAX_RETRY_DELAY_SEC)
    await asyncio.sleep(delay * random.uniform(0.5, 1.0))
