import base64
import binascii
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from cleanup import clean_markdown
from paddleocr import PaddleOCRVL

MODELS_DIR = Path(os.environ.get("OCR_MODELS_DIR", "/app/models"))
VLM_NAME = "PaddleOCR-VL-1.8"
VLM_PORT = 8118
VLM_URL = f"http://127.0.0.1:{VLM_PORT}"
VLM_START_TIMEOUT_SEC = 400


def start_vlm() -> subprocess.Popen:
    """Chạy vLLM bằng Python có sẵn của image nền, tách khỏi môi trường của PaddleOCR."""
    process = subprocess.Popen(
        [
            shutil.which("vllm") or "vllm", "serve", str(MODELS_DIR / VLM_NAME),
            "--served-model-name", VLM_NAME,
            "--host", "127.0.0.1", "--port", str(VLM_PORT),
            # PaddleOCR gửi kích thước ảnh theo từng yêu cầu; chỉ worker này gọi được máy chủ.
            "--trust-request-mm-kwargs",
            "--gpu-memory-utilization", os.environ.get("OCR_GPU_MEMORY", "0.6"),
            "--max-model-len", "16384",
            "--max-num-batched-tokens", "16384",
            "--mm-processor-cache-gb", "0",
            "--no-enable-prefix-caching",
            # Bỏ biên dịch và đo thử VRAM: khởi động còn khoảng 1 phút thay vì 2-3 phút, đổi lại
            # mỗi trang chậm thêm khoảng 2 giây. Mỗi lần đọc tối đa 30 trang nên vẫn xong sớm hơn.
            "--enforce-eager",
            "--skip-mm-profiling",
        ]
    )  # fmt: skip
    deadline = time.monotonic() + VLM_START_TIMEOUT_SEC
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"vLLM stopped while loading (exit {process.returncode}).")
        try:
            with urllib.request.urlopen(f"{VLM_URL}/health", timeout=2):
                return process
        except (urllib.error.URLError, OSError):
            time.sleep(1)
    process.kill()
    raise RuntimeError(f"vLLM was not ready after {VLM_START_TIMEOUT_SEC}s.")


def load_pipeline() -> PaddleOCRVL:
    """PP-DocLayoutV4 (ONNX, CPU) tìm các khối trên trang, PaddleOCR-VL đọc chữ trong từng khối."""
    return PaddleOCRVL(
        layout_detection_model_name="PP-DocLayoutV4",
        layout_detection_model_dir=str(MODELS_DIR / "PP-DocLayoutV4_onnx"),
        vl_rec_backend="vllm-server",
        vl_rec_server_url=f"{VLM_URL}/v1",
        vl_rec_api_model_name=VLM_NAME,
        engine="onnxruntime",
        device="cpu",
    )


def read_page(pipeline: PaddleOCRVL, image: np.ndarray) -> str:
    # Không bật use_ocr_for_image_block: thử trên sách thật thì model bịa chữ từ hình vẽ.
    parts = [page.markdown["markdown_texts"] for page in pipeline.predict(image)]
    return clean_markdown("\n\n".join(parts))


def _decode_image(inp: dict[str, Any]) -> np.ndarray | None:
    try:
        data = base64.b64decode(str(inp.get("image_base64") or ""), validate=True)
    except binascii.Error:
        return None
    if not data:
        return None
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def make_handler(pipeline: PaddleOCRVL, vlm: subprocess.Popen | None):
    def handler(inp: dict[str, Any]) -> dict[str, Any]:
        image = _decode_image(inp)
        if image is None:
            return {"error": "'image_base64' must be a readable image."}
        if vlm is not None and vlm.poll() is not None:
            # Mọi trang sau cũng lỗi nên tắt hẳn để start.sh bật lại, app sẽ gửi lại trang này.
            print("The OCR model stopped.", flush=True)
            os._exit(1)
        # Trang không có chữ trả chuỗi rỗng.
        return {"markdown": read_page(pipeline, image)}

    return handler


def sample_page(lines: int = 30) -> dict[str, str]:
    """Trang chữ tự vẽ, để đọc thử và đo tốc độ máy lúc khởi động."""
    page = np.full((1600, 1100, 3), 255, np.uint8)
    for row in range(lines):
        origin = (100, 150 + 45 * row)
        text = "This is a line of text on the page."
        cv2.putText(page, text, origin, cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
    return {"image_base64": base64.b64encode(cv2.imencode(".png", page)[1].tobytes()).decode()}


def load():
    # Nạp xong model mới nhận việc, để model nằm sẵn trong VRAM giữa các trang.
    vlm = start_vlm()
    try:
        return make_handler(load_pipeline(), vlm)
    except Exception:
        vlm.terminate()  # để lần bật lại không bị chiếm cổng và VRAM
        vlm.wait()
        raise


if __name__ == "__main__":
    from server import serve

    serve(load, sample=sample_page(), port=3002)
