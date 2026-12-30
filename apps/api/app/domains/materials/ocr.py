import base64
import logging

from fastapi import HTTPException, status
from openai import AsyncOpenAI

from app.core.config import settings
from app.core.runpod import RunpodQueueClient
from app.core.temporary_errors import RemoteJobFailed, RemoteJobTimedOut

logger = logging.getLogger(__name__)

# Một trang sách dày chữ hết khoảng 2.000 token. Có trần thì model viết mãi cũng dừng được.
LLM_MAX_TOKENS = 8000
# Gồm cả lúc máy GPU khởi động nguội và các trang gửi trước đang xếp hàng.
WORKER_TIMEOUT_SEC = 600.0
ATTEMPTS = 2


class UnfinishedAnswerError(Exception):
    """Model dừng giữa chừng, chữ của trang bị thiếu hoặc rỗng."""


def _unreadable_page(label: str) -> HTTPException:
    name = label.replace("Page ", "trang ") if label.startswith("Page ") else label
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=f"Không đọc được {name}. Vui lòng thử đọc lại.",
    )


class OCRService:
    """Converts scanned PDF pages or textbook photos into clean Markdown + LaTeX.

    `OCR_PROVIDER=runpod_queue` sends each page to our PaddleOCR-VL worker
    (`infra/runpod/ocr_worker`); `vlm_openai` reuses the main vision-capable LLM.
    """

    async def extract_markdown_from_image(
        self,
        *,
        image_bytes: bytes,
        mime_type: str = "image/png",
        page_label: str = "Page 1",
    ) -> str:
        if settings.OCR_MOCK_MODE:
            return (
                f"## {page_label} (OCR Mock)\n\n"
                "Nội dung trích xuất mẫu từ trang ảnh khi bật `OCR_MOCK_MODE=true`. "
                "Ở môi trường thật, ảnh trang được gửi tới Vision LLM hoặc worker OCR để "
                "nhận diện chữ tiếng Việt, bảng biểu và công thức toán."
            )

        read = self._ask_worker if settings.OCR_PROVIDER == "runpod_queue" else self._ask_llm
        image = base64.b64encode(image_bytes).decode("ascii")
        for attempt in range(1, ATTEMPTS + 1):
            try:
                return await read(image, mime_type, page_label)
            except RemoteJobTimedOut:
                raise  # đã chờ hết hạn, đọc lại chỉ làm giáo viên chờ thêm lần nữa
            except (UnfinishedAnswerError, RemoteJobFailed) as error:
                logger.warning("OCR %s, lần %s không đọc được: %s", page_label, attempt, error)
        raise _unreadable_page(page_label)

    async def _ask_worker(self, b64: str, mime_type: str, page_label: str) -> str:
        client = RunpodQueueClient(
            endpoint_base_url=settings.effective_ocr_base_url,
            api_key=settings.effective_ocr_api_key,
        )
        output = await client.run_and_wait(
            {"image_base64": b64, "mime_type": mime_type}, timeout_sec=WORKER_TIMEOUT_SEC
        )
        # Trang chỉ có hình thì worker trả chuỗi rỗng, đó vẫn là đọc xong.
        if not isinstance(output.get("markdown"), str):
            raise UnfinishedAnswerError("worker không trả chữ của trang")
        return output["markdown"].strip()

    async def _ask_llm(self, b64: str, mime_type: str, page_label: str) -> str:
        data_uri = f"data:{mime_type};base64,{b64}"
        # Chỉ tạo khi cần: AsyncOpenAI báo lỗi nếu thiếu khóa, mà worker OCR thì không dùng tới nó.
        client = AsyncOpenAI(
            base_url=settings.effective_ocr_base_url,
            api_key=settings.effective_ocr_api_key,
            timeout=180.0,
        )
        response = await client.chat.completions.create(
            model=settings.effective_ocr_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Convert the document image into clean Markdown. Keep headings, lists, "
                        "tables, and math equations in LaTeX ($...$ / $$...$$). Output only the "
                        "transcribed content without extra commentary."
                    ),
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Transcribe {page_label} into Markdown:"},
                        {"type": "image_url", "image_url": {"url": data_uri}},
                    ],
                },
            ],
            temperature=0.0,
            **settings.ocr_request_options(max_tokens=LLM_MAX_TOKENS),
        )
        choice = response.choices[0]
        if choice.finish_reason == "length":
            raise UnfinishedAnswerError(f"dài quá {LLM_MAX_TOKENS} token")
        return (choice.message.content or "").strip()
