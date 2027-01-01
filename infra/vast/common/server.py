"""Máy chủ HTTPS nhỏ cho một model. Giọng đọc và đọc chữ mỗi bên chạy một cái, trên cổng riêng."""

import hmac
import json
import logging
import os
import ssl
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

Handler = Callable[[dict[str, Any]], dict[str, Any]]

MAX_BODY_BYTES = 50 * 1024 * 1024
SEND_CHUNK_BYTES = 64 * 1024
# start.sh xem hai file này: lúc có việc gần nhất, và cổng nào đã sẵn sàng.
LAST_JOB = Path("/tmp/last-job")
READY = "/tmp/ready-{port}"

log = logging.getLogger("worker")


def serve(load: Callable[[], Handler], *, sample: dict[str, Any], port: int) -> None:
    """Mở cổng ngay, nạp model rồi chạy thử `sample`. Chưa xong thì trả 503 để app chờ.

    Model hỏng thì cả chương trình tắt, start.sh bật lại.
    """
    logging.basicConfig(level=logging.INFO)
    token = os.environ["WORKER_TOKEN"]
    model: list[Handler] = []
    one_at_a_time = threading.Lock()

    class Request(BaseHTTPRequestHandler):
        timeout = 60  # khách kết nối rồi im lặng

        def do_GET(self) -> None:
            if self._allowed():
                self._reply(200, {"ready": True})

        def do_POST(self) -> None:
            if not self._allowed():
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY_BYTES:
                self._reply(413, {})
                return
            payload = json.loads(self.rfile.read(length))
            LAST_JOB.touch()
            try:
                with one_at_a_time:
                    status, answer = 200, {"result": model[0](payload)}
            except Exception:
                log.exception("Job failed")
                status, answer = 500, {}
            LAST_JOB.touch()
            self._reply(status, answer)

        def _allowed(self) -> bool:
            sent = self.headers.get("Authorization", "")
            if not hmac.compare_digest(sent.encode(), f"Bearer {token}".encode()):
                self._reply(401, {})
                return False
            if not model:
                self._reply(503, {})
                return False
            return True

        def _reply(self, status: int, answer: dict[str, Any]) -> None:
            body = json.dumps(answer).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            # `timeout` tính cho cả một lần ghi, nên ghi từng mẩu: mạng chậm vẫn nhận đủ, chỉ khách
            # ngừng nhận hẳn mới bị ngắt.
            for start in range(0, len(body), SEND_CHUNK_BYTES):
                self.wfile.write(body[start : start + SEND_CHUNK_BYTES])

        def log_message(self, *_args: object) -> None:
            pass

    server = ThreadingHTTPServer(("0.0.0.0", port), Request)
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(os.environ["SSL_CERT"], os.environ["SSL_KEY"])
    # Bắt tay TLS ở luồng của từng khách, để một khách chậm không chặn các khách khác.
    server.socket = context.wrap_socket(
        server.socket, server_side=True, do_handshake_on_connect=False
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()

    handler = load()
    trial = handler(sample)
    if "error" in trial:
        raise RuntimeError(f"Trial run failed: {trial['error']}")
    model.append(handler)
    Path(READY.format(port=port)).touch()
    log.info("Ready on port %s", port)
    threading.Event().wait()
