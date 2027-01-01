"""Thử máy chủ HTTPS khi build, với model giả."""

import json
import os
import socket
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request

import server

PORT = 3001
BIG_ANSWER_BYTES = 3_000_000
loaded = threading.Event()


def use_slow_network(timeout_sec: float) -> None:
    class SlowServer(server.ThreadingHTTPServer):
        def __init__(self, address: tuple[str, int], handler: type) -> None:
            handler.timeout = timeout_sec
            super().__init__(address, handler)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 64 * 1024)

    server.ThreadingHTTPServer = SlowServer


def load() -> server.Handler:
    loaded.wait()
    return lambda payload: {"echo": payload["text"] * payload.get("times", 1)}


def ask(token: str, payload: dict | None = None) -> tuple[int, dict]:
    request = urllib.request.Request(
        f"https://127.0.0.1:{PORT}/",
        json.dumps(payload).encode() if payload is not None else None,
        {"Authorization": f"Bearer {token}"},
    )
    context = ssl._create_unverified_context()
    try:
        with urllib.request.urlopen(request, timeout=10, context=context) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, {}


def read_slowly() -> int:
    """Nhận câu trả lời dài trong khoảng 6 giây, như qua mạng chậm. Trả số byte nhận được."""
    raw = socket.socket()
    raw.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 64 * 1024)
    raw.connect(("127.0.0.1", PORT))
    body = json.dumps({"text": "a", "times": BIG_ANSWER_BYTES}).encode()
    head = f"POST / HTTP/1.1\r\nAuthorization: Bearer khoa\r\nContent-Length: {len(body)}\r\n\r\n"
    received = 0
    with ssl._create_unverified_context().wrap_socket(raw) as client:
        client.sendall(head.encode() + body)
        while piece := client.recv(16 * 1024):
            received += len(piece)
            time.sleep(0.03)
    return received


def wait_for(status: int) -> None:
    for _ in range(50):
        try:
            if ask("khoa")[0] == status:
                return
        except urllib.error.URLError:
            pass
        time.sleep(0.1)
    raise SystemExit(f"Server never answered {status}")


if __name__ == "__main__":
    folder = tempfile.mkdtemp()
    key, cert = f"{folder}/key", f"{folder}/cert"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=test",
         "-keyout", key, "-out", cert],
        check=True, capture_output=True,
    )  # fmt: skip
    os.environ.update(WORKER_TOKEN="khoa", SSL_KEY=key, SSL_CERT=cert)
    # Hạn ngắn và bộ đệm gửi nhỏ để thử mạng chậm trong vài giây.
    use_slow_network(timeout_sec=2)
    options = {"sample": {"text": "mẫu"}, "port": PORT}
    threading.Thread(target=server.serve, args=(load,), kwargs=options, daemon=True).start()

    wait_for(503)  # đang nạp model
    loaded.set()
    wait_for(200)
    assert ask("sai")[0] == 401
    assert ask("sai", {"text": "x"})[0] == 401
    assert ask("khoa", {"text": "Xin chào"}) == (200, {"result": {"echo": "Xin chào"}})
    assert ask("khoa", {})[0] == 500  # việc hỏng không làm chết máy chủ
    assert ask("khoa", {"text": "a"})[0] == 200
    assert read_slowly() > BIG_ANSWER_BYTES  # gửi lâu hơn hạn vẫn nhận đủ
    print("Server OK")
