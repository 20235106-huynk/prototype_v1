"""Thử image khi build. Máy build không có GPU nên phần đọc chữ được thay bằng một máy chủ giả;
phần dò bố cục, ghép trang và dọn Markdown chạy thật, không có mạng."""

import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import handler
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


table = '<table border=1><tr><td colspan="2">A</td></tr><tr><td>1</td><td>|x|</td></tr></table>'
assert clean_markdown(table) == "| A |  |\n| --- | --- |\n| 1 | \\|x\\| |"
assert clean_markdown('<div><img src="a.jpg"/></div>\n\nCho $ x $.') == "Cho $x$."

# Bản vLLM hỏng thư viện thì tắt ngay ở bước này, không cần GPU cũng thấy.
VLLM_IMPORTS = "import vllm.entrypoints.cli.benchmark.main, vllm.entrypoints.cli.serve"
subprocess.run(["python3", "-c", VLLM_IMPORTS], check=True)
assert list((handler.MODELS_DIR / handler.VLM_NAME).glob("*.safetensors")), "weights are missing"

server = ThreadingHTTPServer(("127.0.0.1", handler.VLM_PORT), FakeVLM)
threading.Thread(target=server.serve_forever, daemon=True).start()
read = handler.make_handler(handler.load_pipeline(), None)

result = read(handler.sample_page())
assert TEXT in result["markdown"], result
assert read(handler.sample_page(lines=0)) == {"markdown": ""}
assert "error" in read({"image_base64": "eHh4"})
assert "error" in read({})
print("OCR worker OK")
