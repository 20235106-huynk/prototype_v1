"""infra/vps/smoke-test.sh chạy thật bằng bash, gọi vào một server giả."""

import json
import os
import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).parents[3]
SCRIPT = REPO / "infra/vps/smoke-test.sh"
EMAIL = "smoke@example.com"
# Dấu nháy, gạch chéo ngược và $ hay làm hỏng JSON ghép bằng shell.
PASSWORD = 'mat "khau" \\ $HOME thu'
TOKEN = "token-chi-dung-trong-test"


class FakeSite(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.requests: list[str] = []
        self.logins: list[Any] = []
        self.answers: dict[str, tuple[int, Any]] = {
            "GET /": (200, "<html></html>"),
            "GET /health": (200, {"status": "ok", "database": "ok", "redis": "ok"}),
            "GET /api/v1/packs": (
                200,
                [{"id": str(n), "pedagogical_framework": "5E"} for n in range(7)],
            ),
            "POST /api/v1/auth/login": (200, {"access_token": TOKEN, "refresh_token": "r"}),
            "GET /api/v1/credits": (200, {"credit_balance": 0, "transactions": []}),
        }

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"


class Handler(BaseHTTPRequestHandler):
    server: FakeSite

    def _answer(self) -> None:
        name = f"{self.command} {self.path}"
        self.server.requests.append(name)
        status, body = self.server.answers.get(name, (404, {"detail": "Not Found"}))
        if name == "POST /api/v1/auth/login":
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.server.logins.append((self.headers.get("Content-Type"), json.loads(raw)))
        if name == "GET /api/v1/credits" and self.headers.get("Authorization") != f"Bearer {TOKEN}":
            status, body = 401, {"detail": "Not authenticated"}
        data = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = _answer

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def site() -> Iterator[FakeSite]:
    server = FakeSite()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def run(site_url: str, **env: str) -> subprocess.CompletedProcess[str]:
    values = {
        "PATH": os.environ["PATH"],
        "SMOKE_WEB_URL": f"{site_url}/",
        "SMOKE_API_URL": site_url,
        "SMOKE_EMAIL": EMAIL,
        "SMOKE_PASSWORD": PASSWORD,
    } | env
    return subprocess.run(
        ["bash", str(SCRIPT)], env=values, capture_output=True, text=True, timeout=60
    )


def lines(result: subprocess.CompletedProcess[str], mark: str) -> list[str]:
    return [line for line in result.stdout.splitlines() if line.startswith(f"[{mark}]")]


def test_healthy_site_passes_five_steps(site):
    result = run(site.url)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (len(lines(result, "PASS")), lines(result, "FAIL")) == (5, [])
    assert site.requests == list(site.answers)
    [(content_type, body)] = site.logins
    assert content_type.startswith("application/json")
    assert body == {"email": EMAIL, "password": PASSWORD}


def test_secrets_never_printed(site):
    site.answers["GET /api/v1/credits"] = (500, "boom")
    result = run(site.url)
    output = result.stdout + result.stderr

    assert result.returncode != 0
    assert PASSWORD not in output
    assert TOKEN not in output


def test_secrets_not_in_curl_arguments(site, tmp_path):
    """Thay curl bằng bản ghi lại tham số rồi gọi curl thật."""
    log = tmp_path / "args"
    fake = tmp_path / "curl"
    real = subprocess.run(["which", "curl"], capture_output=True, text=True).stdout.strip()
    fake.write_text(f'#!/bin/bash\nprintf "%s\\n" "$@" >> "{log}"\nexec {real} "$@"\n')
    fake.chmod(0o755)

    result = run(site.url, PATH=f"{tmp_path}:{os.environ['PATH']}")

    assert result.returncode == 0, result.stdout + result.stderr
    arguments = log.read_text()
    assert "/health" in arguments
    assert TOKEN not in arguments
    assert "khau" not in arguments


@pytest.mark.parametrize(
    ("request_name", "answer", "passed", "reason"),
    [
        ("GET /", (502, "bad gateway"), 0, "502"),
        (
            "GET /health",
            (503, {"status": "error", "database": "ok", "redis": "error"}),
            1,
            "redis",
        ),
        ("GET /api/v1/packs", (200, [{"id": "1", "pedagogical_framework": "5E"}]), 2, "1"),
        ("POST /api/v1/auth/login", (401, {"detail": "Sai mật khẩu"}), 3, "401"),
        ("GET /api/v1/credits", (200, {"credit_balance": None, "transactions": []}), 4, ""),
    ],
)
def test_stops_at_first_failed_step(site, request_name, answer, passed, reason):
    site.answers[request_name] = answer
    result = run(site.url)

    assert result.returncode != 0
    assert len(lines(result, "PASS")) == passed
    [failed] = lines(result, "FAIL")
    assert reason in failed.lower()
    assert site.requests[-1] == request_name


def test_pretty_printed_json_is_read(site):
    status, body = site.answers["GET /health"]
    site.answers["GET /health"] = (status, json.dumps(body, indent=2))
    site.answers["POST /api/v1/auth/login"] = (200, json.dumps({"access_token": TOKEN}, indent=2))

    assert run(site.url).returncode == 0


def test_dead_server_is_a_clear_failure():
    result = run("http://127.0.0.1:9")

    assert result.returncode != 0
    assert len(lines(result, "FAIL")) == 1


@pytest.mark.parametrize("missing", ["SMOKE_EMAIL", "SMOKE_PASSWORD"])
def test_missing_account_stops_before_any_request(site, missing):
    result = run(site.url, **{missing: ""})

    assert result.returncode == 2
    assert missing in result.stderr
    assert site.requests == []


def test_make_target_runs_the_script():
    result = subprocess.run(
        ["make", "-n", "smoke-test"], cwd=REPO, capture_output=True, text=True, timeout=30
    )
    assert "infra/vps/smoke-test.sh" in result.stdout
