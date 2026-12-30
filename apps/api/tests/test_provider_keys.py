"""Khóa API chỉ được gửi tới đúng nhà cung cấp của nó."""

from app.core.config import Settings


def _settings(**values: str) -> Settings:
    keys = {"RUNPOD_API_KEY": "runpod", "LLM_API_KEY": "", "IMAGE_GEN_API_KEY": "", "OCR_API_KEY": ""}
    return Settings(_env_file=None, **(keys | values))


def test_runpod_key_is_only_used_on_runpod():
    config = _settings()
    assert config.effective_llm_api_key == "not-needed"
    assert config.effective_image_api_key == ""
    assert config.effective_ocr_api_key == "not-needed"
    assert config.effective_tts_api_key == "runpod"
    assert _settings(OCR_PROVIDER="runpod_queue").effective_ocr_api_key == "runpod"


def test_images_share_the_llm_key_only_on_the_same_provider():
    assert _settings(LLM_API_KEY="llm").effective_image_api_key == "llm"
    other = _settings(LLM_API_KEY="llm", IMAGE_GEN_BASE_URL="https://images.example/v1")
    assert other.effective_image_api_key == ""
