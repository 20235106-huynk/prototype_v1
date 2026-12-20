import base64

from openai import AsyncOpenAI

from app.core.config import settings
from app.core.runpod import RunpodQueueClient


class OCRService:
    """Converts scanned PDF pages or textbook photos into clean Markdown + LaTeX.

    By default (`OCR_PROVIDER=vlm_openai`), this reuses the main vision-capable LLM
    endpoint so we don't have to pay for a separate OCR GPU worker.
    """

    def __init__(self) -> None:
        self._client = AsyncOpenAI(
            base_url=settings.effective_ocr_base_url,
            api_key=settings.effective_ocr_api_key,
            timeout=180.0,
        )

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

        b64 = base64.b64encode(image_bytes).decode("ascii")

        if settings.OCR_PROVIDER == "runpod_queue":
            client = RunpodQueueClient(
                endpoint_base_url=settings.effective_ocr_base_url,
                api_key=settings.effective_ocr_api_key,
            )
            output = await client.run_and_wait(
                {
                    "image_base64": b64,
                    "mime_type": mime_type,
                    "output_format": "markdown",
                }
            )
            return str(output.get("markdown") or output.get("text") or "").strip()

        data_uri = f"data:{mime_type};base64,{b64}"
        response = await self._client.chat.completions.create(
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
        )
        return (response.choices[0].message.content or "").strip()
