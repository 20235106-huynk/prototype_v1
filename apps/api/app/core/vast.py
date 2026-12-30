import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import random
import ssl
from typing import Any, Literal

import httpx

from app.core.temporary_errors import RemoteJobFailed, is_temporary

logger = logging.getLogger(__name__)

CONSOLE_URL = "https://console.vast.ai"
# Nhãn của máy, cổng của từng model và cách tính khóa phải khớp với infra/vast/gpu.py.
MACHINE_LABEL = "lecture-gpu"
PORTS = {"tts": 3001, "ocr": 3002}
# Chờ lâu nhất giữa hai lần hỏi máy: máy vừa sẵn sàng là biết sớm.
MAX_RETRY_DELAY_SEC = 5.0

_machine_ssl: ssl.SSLContext | None = None


async def _machine_ssl_context(client: httpx.AsyncClient) -> ssl.SSLContext:
    """Chứng chỉ của máy do Vast tự ký, nên phải tin thêm chứng chỉ gốc của họ."""
    global _machine_ssl
    if _machine_ssl is None:
        response = await client.get(f"{CONSOLE_URL}/static/jvastai_root.cer")
        response.raise_for_status()
        context = ssl.create_default_context(cadata=response.text)
        # Chứng chỉ gốc này thiếu một cờ mà chế độ nghiêm ngặt đòi (SDK của Vast cũng tắt như vậy).
        # Chữ ký và địa chỉ máy vẫn được kiểm tra.
        context.verify_flags &= ~ssl.VERIFY_X509_STRICT
        _machine_ssl = context
    return _machine_ssl


class GpuMachineOff(RuntimeError):
    """Chưa có ai bật máy GPU (make gpu-up), chờ thêm cũng không có."""


def _machine_key(api_key: str) -> str:
    """Khóa để gọi máy, tính từ khóa tài khoản nên không phải lưu hay chép thêm gì."""
    return hmac.new(api_key.encode(), MACHINE_LABEL.encode(), hashlib.sha256).hexdigest()


def _service_url(machine: dict[str, Any], service: str) -> str | None:
    """Địa chỉ HTTPS của một model trên máy. None nếu máy còn đang tải image."""
    ports = (machine.get("ports") or {}).get(f"{PORTS[service]}/tcp")
    address = (machine.get("public_ipaddr") or "").strip()
    if machine.get("actual_status") != "running" or not ports or not address:
        return None
    # Bài của giáo viên chỉ được gửi tới một máy trên internet, không vào mạng nội bộ.
    if not ipaddress.ip_address(address).is_global:
        raise RemoteJobFailed(f"Refusing GPU machine address {address!r}.")
    return f"https://{address}:{ports[0]['HostPort']}/"


class VastClient:
    """Gửi một việc tới máy GPU đang thuê trên Vast.ai và chờ kết quả.

    Máy đang khởi động hoặc mất kết nối giữa chừng thì chờ rồi gửi lại: các việc ở đây làm lại vẫn
    ra một kết quả. Chưa bật máy thì báo lỗi ngay.
    """

    def __init__(self, service: Literal["tts", "ocr"], api_key: str) -> None:
        self.service = service
        self.api_key = api_key

    async def run_and_wait(
        self, payload: dict[str, Any], *, timeout_sec: float = 600.0
    ) -> dict[str, Any]:
        """`timeout_sec` gồm cả lúc chờ máy khởi động và chờ các việc gửi trước."""
        try:
            async with asyncio.timeout(timeout_sec), httpx.AsyncClient(timeout=30.0) as client:
                return await self._run(client, payload)
        except TimeoutError as error:
            raise TimeoutError(
                f"GPU machine did not finish the {self.service} job within {timeout_sec}s."
            ) from error

    async def _run(self, client: httpx.AsyncClient, payload: dict[str, Any]) -> dict[str, Any]:
        attempt = 0
        while True:
            try:
                # Hỏi lại địa chỉ mỗi lần, vì máy có thể vừa được thay bằng máy khác.
                if url := await self._find_service(client):
                    return await self._send(client, url, payload)
            except httpx.HTTPError as error:
                if not is_temporary(error):
                    raise
                logger.warning("GPU machine (%s): %r, trying again", self.service, error)
            attempt += 1
            await _pause(attempt)

    async def _find_service(self, client: httpx.AsyncClient) -> str | None:
        response = await client.get(
            f"{CONSOLE_URL}/api/v1/instances/",
            params={"select_filters": json.dumps({"label": {"eq": MACHINE_LABEL}}), "limit": 25},
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        response.raise_for_status()
        machines = response.json()["instances"]
        if not machines:
            raise GpuMachineOff("The GPU machine is off. Start it with: make gpu-up")
        urls = (_service_url(machine, self.service) for machine in machines)
        return next((url for url in urls if url), None)

    async def _send(
        self, client: httpx.AsyncClient, url: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        context = await _machine_ssl_context(client)
        # Không đặt hạn đọc: hạn chung ở run_and_wait đã gồm cả lúc việc xếp hàng trong máy.
        timeout = httpx.Timeout(10.0, read=None)
        async with httpx.AsyncClient(verify=context, timeout=timeout) as machine:
            response = await machine.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {_machine_key(self.api_key)}"},
            )
        if response.status_code == 500:
            raise RemoteJobFailed(f"GPU machine could not do the {self.service} job.")
        response.raise_for_status()
        output = response.json().get("result")
        if not isinstance(output, dict):
            raise RemoteJobFailed(f"GPU machine returned no {self.service} result.")
        if "error" in output:
            raise RemoteJobFailed(f"GPU machine ({self.service}): {output['error']}")
        return output


async def _pause(attempt: int) -> None:
    """Giãn dần, cộng một khoảng ngẫu nhiên để nhiều việc không hỏi lại cùng lúc."""
    delay = min(2.0 ** min(attempt - 1, 10), MAX_RETRY_DELAY_SEC)
    await asyncio.sleep(delay * random.uniform(0.5, 1.0))
