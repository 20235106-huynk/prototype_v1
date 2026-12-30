"""Thử image khi build. Máy build không có GPU nên phần đọc chữ được thay bằng một máy chủ giả;
phần dò bố cục, ghép trang và dọn Markdown chạy thật, không có mạng."""

import base64
import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import handler
import numpy as np
from cleanup import clean_markdown

TEXT = "Mệnh đề"


class FakeVLM(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        choice = {
            "index": 0,
            "finish_reason": "stop",
            "message": {"role": "assistant", "content": TEXT},
        }
        body = {"id": "1", "object": "chat.completion", "created": 0, "model": handler.VLM_NAME}
        payload = json.dumps(body | {"choices": [choice]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args: object) -> None:
        pass


def _page(*lines: str) -> str:
    page = np.full((1600, 1100, 3), 255, np.uint8)
    for row, line in enumerate(lines):
        cv2.putText(page, line, (100, 200 + 60 * row), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
    return base64.b64encode(cv2.imencode(".png", page)[1].tobytes()).decode()


table = '<table border=1><tr><td colspan="2">A</td></tr><tr><td>1</td><td>|x|</td></tr></table>'
assert clean_markdown(table) == "| A |  |\n| --- | --- |\n| 1 | \\|x\\| |"
assert clean_markdown('<div><img src="a.jpg"/></div>\n\nCho $ x $.') == "Cho $x$."

assert shutil.which("vllm"), "vLLM is missing"
assert list((handler.MODELS_DIR / handler.VLM_NAME).glob("*.safetensors")), "weights are missing"

server = ThreadingHTTPServer(("127.0.0.1", int(handler.VLM_URL.rsplit(":", 1)[1])), FakeVLM)
threading.Thread(target=server.serve_forever, daemon=True).start()
read = handler.make_handler(handler.load_pipeline(), None)

text = ["This is a line of text on the page."] * 8
result = read({"input": {"image_base64": _page(*text)}})
assert TEXT in result["markdown"], result
assert read({"input": {"image_base64": _page()}}) == {"markdown": ""}
assert "error" in read({"input": {"image_base64": "eHh4"}})
assert "error" in read({"input": {}})
print("OCR worker OK")
