"""Thử phần nối với Vast.ai khi build: chạy PyWorker thật với model giả, không có mạng."""

import json
import multiprocessing
import os
import time
import urllib.error
import urllib.request

import pyworker

PORT = 3000


def echo(payload: dict) -> dict:
    return {"echo": payload["text"]}


def run_worker() -> None:
    os.environ.update(
        CONTAINER_ID="1",
        PUBLIC_IPADDR="127.0.0.1",
        WORKER_PORT=str(PORT),
        REPORT_ADDR="http://127.0.0.1:9",
        UNSECURED="true",
        USE_SSL="false",
        **{f"VAST_TCP_PORT_{PORT}": str(PORT)},
    )
    pyworker.serve(lambda: echo, sample={"text": "mẫu"})


def ask(text: str) -> dict:
    auth = {
        "cost": "100",
        "endpoint": "x",
        "reqnum": 1,
        "request_idx": 1,
        "signature": "",
        "url": "",
    }
    body = json.dumps({"auth_data": auth, "session_id": None, "payload": {"text": text}}).encode()
    headers = {"Content-Type": "application/json"}
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}{pyworker.ROUTE}", body, headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


if __name__ == "__main__":
    worker = multiprocessing.Process(target=run_worker, daemon=True)
    worker.start()
    for _ in range(60):
        try:
            answer = ask("Xin chào")
            break
        except (urllib.error.URLError, OSError):
            assert worker.is_alive(), "PyWorker stopped"
            time.sleep(1)
    else:
        raise SystemExit("PyWorker did not answer")
    worker.kill()
    assert answer == {"result": {"echo": "Xin chào"}}, answer
    print("PyWorker OK")
