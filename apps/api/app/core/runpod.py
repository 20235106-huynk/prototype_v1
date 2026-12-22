import asyncio
import time
from typing import Any

import httpx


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
        deadline = time.monotonic() + timeout_sec
        async with httpx.AsyncClient(timeout=60.0) as client:
            submit_resp = await client.post(
                f"{self.base_url}/run",
                json={"input": payload},
                headers=self.headers,
            )
            submit_resp.raise_for_status()
            job_data = submit_resp.json()
            job_id = job_data.get("id")
            if not job_id:
                raise RuntimeError(f"Runpod /run did not return a job id: {job_data}")

            while time.monotonic() < deadline:
                status_resp = await client.get(
                    f"{self.base_url}/status/{job_id}",
                    headers=self.headers,
                )
                status_resp.raise_for_status()
                body = status_resp.json()
                state = body.get("status")

                if state == "COMPLETED":
                    output = body.get("output")
                    return output if isinstance(output, dict) else {"output": output}

                if state in {"FAILED", "CANCELLED", "TIMED_OUT"}:
                    raise RuntimeError(
                        f"Runpod job {job_id} failed ({state}): {body.get('error') or body}"
                    )

                await asyncio.sleep(poll_interval_sec)

            raise TimeoutError(f"Runpod job {job_id} timed out after {timeout_sec}s.")


# TODO(PR-AI-05): Thêm prewarm_endpoints_background(): ping endpoint Runpod, không chờ kết quả.
# Chỉ chạy khi tắt mock, khóa 3 phút trên Redis; lỗi chỉ ghi logger.debug.
