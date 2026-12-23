import asyncio
import logging
import random
from typing import Any

import anyio
import httpx

logger = logging.getLogger(__name__)

FINISHED_STATES = {"COMPLETED", "FAILED", "CANCELLED", "TIMED_OUT"}
# Gửi lệnh hủy không được giữ chân người gọi lâu.
CANCEL_TIMEOUT_SEC = 5.0
# Lỗi tạm thời khi hỏi trạng thái: job vẫn chạy trên Runpod, chờ rồi hỏi lại.
RETRY_STATUS_CODES = {429, 502, 503, 504}
MAX_RETRY_DELAY_SEC = 30.0


def _is_temporary(error: httpx.HTTPError) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code in RETRY_STATUS_CODES
    return isinstance(error, httpx.TransportError)  # mất mạng, hết giờ chờ một yêu cầu


class RunpodQueueClient:
    """Submits jobs to Runpod `/run` and polls `/status/{id}`.

    We avoid `/runsync` because cold starts on 24GB-48GB GPU workers can exceed 60s
    and trigger HTTP gateway timeouts.
    """

    def __init__(self, endpoint_base_url: str, api_key: str) -> None:
        self.base_url = endpoint_base_url.rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    async def run_and_wait(
        self,
        payload: dict[str, Any],
        *,
        poll_interval_sec: float = 2.0,
        timeout_sec: float = 300.0,
    ) -> dict[str, Any]:
        deadline = asyncio.get_running_loop().time() + timeout_sec
        async with httpx.AsyncClient(timeout=60.0) as client:
            job_id = await self._submit(client, payload)
            # Bỏ chờ vì lý do gì (quá giờ, bị dừng, lỗi) thì cũng hủy job, để GPU khỏi chạy tiếp
            # và tính tiền.
            try:
                async with asyncio.timeout_at(deadline):
                    body = await self._wait_until_finished(client, job_id, poll_interval_sec)
            except TimeoutError as error:
                await self._cancel(client, job_id)
                raise TimeoutError(
                    f"Runpod job {job_id} timed out after {timeout_sec}s."
                ) from error
            except BaseException:
                await self._cancel(client, job_id)
                raise

        state = body["status"]
        if state != "COMPLETED":
            raise RuntimeError(f"Runpod job {job_id} failed ({state}): {body.get('error') or body}")
        output = body.get("output")
        return output if isinstance(output, dict) else {"output": output}

    async def _submit(self, client: httpx.AsyncClient, payload: dict[str, Any]) -> str:
        # Không tự gửi lại: lần đầu có thể đã vào hàng đợi, gửi nữa là trả tiền hai job.
        response = await client.post(
            f"{self.base_url}/run", json={"input": payload}, headers=self.headers
        )
        response.raise_for_status()
        job_data = response.json()
        job_id = job_data.get("id")
        if not job_id:
            raise RuntimeError(f"Runpod /run did not return a job id: {job_data}")
        return job_id

    async def _wait_until_finished(
        self, client: httpx.AsyncClient, job_id: str, poll_interval_sec: float
    ) -> dict[str, Any]:
        delay = poll_interval_sec
        while True:
            try:
                response = await client.get(
                    f"{self.base_url}/status/{job_id}", headers=self.headers
                )
                response.raise_for_status()
            except httpx.HTTPError as error:
                if not _is_temporary(error):
                    raise
                # Giãn dần, cộng một khoảng ngẫu nhiên để nhiều job không hỏi lại cùng lúc.
                delay = min(delay * 2, MAX_RETRY_DELAY_SEC)
                logger.warning("Status of Runpod job %s unavailable: %r", job_id, error)
                await asyncio.sleep(delay * random.uniform(1.0, 1.5))
                continue
            body = response.json()
            if body.get("status") in FINISHED_STATES:
                return body
            delay = poll_interval_sec
            await asyncio.sleep(delay)

    async def _cancel(self, client: httpx.AsyncClient, job_id: str) -> None:
        """Bảo Runpod bỏ job. Hủy không được thì chỉ ghi log, để lỗi gốc vẫn tới người gọi."""
        try:
            # Che việc hủy task, nếu không lệnh này bị hủy trước khi kịp gửi.
            with anyio.fail_after(CANCEL_TIMEOUT_SEC, shield=True):
                response = await client.post(
                    f"{self.base_url}/cancel/{job_id}", headers=self.headers
                )
                response.raise_for_status()
        except Exception:
            logger.warning("Could not cancel Runpod job %s", job_id, exc_info=True)


# TODO(PR-AI-05): Thêm prewarm_endpoints_background(): ping endpoint Runpod, không chờ kết quả.
# Chỉ chạy khi tắt mock, khóa 3 phút trên Redis; lỗi chỉ ghi logger.debug.
