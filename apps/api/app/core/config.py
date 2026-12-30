import json
from functools import lru_cache
from typing import Any, ClassVar, Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # File .env ở gốc repo, tính từ apps/api (nơi chạy mọi lệnh make và pytest).
        # Trong Docker không có file này; docker-compose truyền biến môi trường vào thẳng.
        env_file="../../.env",
        env_file_encoding="utf-8",
        extra="ignore",
        # Lỗi cấu hình được in ra log, không được kèm giá trị của khóa và mật khẩu.
        hide_input_in_errors=True,
    )

    APP_NAME: str = "AI Lecture Studio"
    # "development" và "test" được dùng khóa mặc định; giá trị khác phải đặt khóa thật.
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    SECRET_KEY: str = "change-me-to-a-long-random-secret-key-in-production"
    # Ký cookie đăng nhập của trang /admin, tách khỏi khóa ký JWT.
    ADMIN_SESSION_SECRET_KEY: str = "change-me-to-another-long-random-key-for-admin-sessions"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    ALLOW_PUBLIC_REGISTRATION: bool = False

    FIRST_ADMIN_EMAIL: str = "admin@example.com"
    FIRST_ADMIN_PASSWORD: str = "AdminPassword123!"
    FIRST_ADMIN_NAME: str = "System Admin"

    DATABASE_URL: str = "postgresql+asyncpg://lecture_user:lecture_password@localhost:5432/lecture_db"
    REDIS_URL: str = "redis://localhost:6379/0"

    # Object storage: MinIO locally, Cloudflare R2 in production
    STORAGE_BACKEND: Literal["s3", "local"] = "s3"
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_PUBLIC_URL: str = "http://localhost:9000"
    S3_PUBLIC_URL_INCLUDE_BUCKET: bool = True
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "lecture-assets"
    S3_REGION: str = "auto"
    LOCAL_STORAGE_DIR: str = "/tmp/lecture-storage"
    # Kho riêng tư cho video và tài liệu gốc: chỉ mở được bằng URL có hạn.
    S3_PRIVATE_BUCKET_NAME: str = "lecture-private"
    LOCAL_PRIVATE_STORAGE_DIR: str = "/tmp/lecture-storage-private"
    # Địa chỉ S3 mà trình duyệt mở được, dùng để ký URL có hạn. Để trống thì dùng S3_ENDPOINT_URL.
    # Không dùng tên miền công khai của R2: URL ký chỉ chạy trên địa chỉ S3.
    S3_PUBLIC_ENDPOINT_URL: str = ""
    # Mặc định 3 giờ, đủ cho một buổi xem. R2 cho tối đa 7 ngày.
    SIGNED_URL_EXPIRE_SECONDS: int = Field(default=3 * 60 * 60, ge=60, le=7 * 24 * 60 * 60)

    # Khóa Runpod, chỉ dùng cho dịch vụ chạy trên Runpod (giọng đọc)
    RUNPOD_API_KEY: str = ""

    # LLM gọi qua API của nhà cung cấp, chuẩn OpenAI (spec/decisions/009)
    LLM_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "deepseek/deepseek-v4.1-flash-1214"
    # "json_schema" buộc AI trả đúng cấu trúc, chỉ dùng khi nhà cung cấp hỗ trợ.
    LLM_STRUCTURED_OUTPUT_MODE: Literal["json_object", "json_schema"] = "json_object"
    # Mức "suy nghĩ" của model trước khi trả lời, càng thấp càng nhanh và rẻ. Để trống thì không gửi,
    # model dùng mức mặc định của nó. Chỉ đặt khi nhà cung cấp hỗ trợ tham số reasoning_effort.
    LLM_REASONING_EFFORT: Literal["", "none", "low", "medium", "high"] = ""
    # Trần token cho một câu trả lời, gồm cả phần "suy nghĩ". Chặn lúc model viết mãi không dừng.
    LLM_MAX_OUTPUT_TOKENS: int = 40000
    LLM_MOCK_MODE: bool = True

    # Tạo hình minh họa cho slide, gọi API kiểu OpenAI (/images/generations)
    # Tắt thì giáo viên không thấy nút tạo hình AI, vẫn tự thêm hình được.
    IMAGE_GEN_ENABLED: bool = True
    IMAGE_GEN_BASE_URL: str = "https://openrouter.ai/api/v1"
    IMAGE_GEN_API_KEY: str = ""
    IMAGE_GEN_MODEL: str = "black-forest-labs/flux.2-klein-4b"
    # Model tách nền cho sticker, nhân vật: nhận hình vừa vẽ, trả hình nền trong suốt.
    IMAGE_CUTOUT_MODEL: str = "recraft/remove-background"
    IMAGE_GEN_MOCK_MODE: bool = True

    # Voice synthesis (TTS)
    TTS_PROVIDER: Literal["openai", "runpod_queue"] = "runpod_queue"
    TTS_BASE_URL: str = "https://api.runpod.ai/v2/<TTS_ENDPOINT_ID>"
    TTS_API_KEY: str = ""
    TTS_DEFAULT_VOICE: str = "vi-female-1"
    TTS_MOCK_MODE: bool = True

    # OCR cho PDF scan và ảnh chụp (spec/decisions/010).
    # "runpod_queue": worker PaddleOCR-VL riêng, bắt buộc có OCR_BASE_URL.
    # "vlm_openai": LLM đọc được ảnh; để trống OCR_BASE_URL và OCR_MODEL thì dùng luôn LLM chính.
    OCR_PROVIDER: Literal["vlm_openai", "runpod_queue"] = "vlm_openai"
    OCR_BASE_URL: str = ""
    OCR_API_KEY: str = ""
    OCR_MODEL: str = ""
    OCR_MOCK_MODE: bool = True
    OCR_MIN_CHARS_PER_PAGE: int = 50
    # Đổi thì sửa cả MAX_PAGES ở apps/web/src/features/create-lecture/page-range.ts.
    OCR_MAX_PAGES: int = 30

    # Document section indexing & optional pgvector embeddings
    EMBEDDING_ENABLED: bool = False
    EMBEDDING_BASE_URL: str = ""
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    # Không đọc từ môi trường: số chiều phải khớp cột vector trong DB, muốn đổi thì viết migration.
    EMBEDDING_DIM: ClassVar[int] = 1024
    ENABLE_SEMANTIC_SECTION_SUMMARY: bool = True
    ENABLE_GROUNDING_VERIFIER: bool = True

    # Ngưỡng giống nhau tối thiểu để tái sử dụng hình trong kho (cosine similarity).
    ELEMENT_REUSE_SIMILARITY_THRESHOLD: float = Field(default=0.86, ge=0.0, le=1.0)
    # Lecture composition & review thresholds
    AGENT_MAX_REVISION_LOOPS: int = 2
    # Số lần tối đa đọc lại cả bài để tinh chỉnh sau khi soạn xong; 0 là tắt.
    AGENT_DECK_POLISH_LOOPS: int = 2
    AGENT_MIN_APPROVAL_SCORE: float = 8.0
    # Số phần của một bài được soạn cùng lúc.
    AGENT_CHAPTER_BATCH_SIZE: int = 3

    # Trần an toàn cho số slide của một bài, để chặn chi phí bất thường. Không dùng để tính số slide:
    # AI soạn tới khi đủ nội dung.
    MAX_DECK_SLIDES: int = 60

    # Chỉ dùng để chia số slide giáo viên đã đặt cho các phần, và cho chế độ mock.
    SLIDE_MINUTES_TEACHING: int = 3  # mở đầu, kiến thức mới
    SLIDE_MINUTES_PRACTICE: int = 5  # luyện tập, vận dụng: học sinh cần thời gian làm bài

    # Video rendering service (Remotion primary, FFmpeg fallback)
    RENDERER_ENGINE: Literal["remotion", "ffmpeg_pillow"] = "remotion"
    REMOTION_SERVICE_URL: str = "http://localhost:4000"
    REMOTION_API_TOKEN: str = "internal-renderer-token"

    # Optional external academic PDF parser (Docling / MinerU)
    PARSER_BACKEND: Literal["hybrid_pymupdf", "docling_http", "mineru_http"] = "hybrid_pymupdf"
    PARSER_SERVICE_URL: str = ""

    # Vẽ hình khoa học: chương trình Tectonic và bộ nhớ đệm gói LaTeX đã nạp sẵn.
    TECTONIC_BIN: str = "tectonic"
    TECTONIC_CACHE_DIR: str = "/opt/tectonic-cache"

    # Credit pricing & daily free quotas per account (UTC day, successful runs only)
    DEFAULT_USER_CREDITS: int = 100
    COST_SLIDE_GENERATION: int = 10
    COST_IMAGE_PER_SLIDE: int = 2
    COST_VIDEO_EXPORT: int = 15
    COST_SLIDE_REWRITE: int = 1
    COST_OVER_QUOTA_RUN: int = 1
    # Cập nhật video: phí cố định + phí mỗi slide đọc lại, tối đa bằng COST_VIDEO_EXPORT.
    COST_VIDEO_UPDATE_BASE: int = 2
    COST_VIDEO_UPDATE_PER_SLIDE: int = 1
    # Hạn mức miễn phí mỗi ngày theo tài khoản (vượt ngưỡng thu COST_OVER_QUOTA_RUN).
    DAILY_FREE_CURRICULUM_EXTRACTIONS: int = 5
    DAILY_FREE_OUTLINE_RUNS: int = 15
    DAILY_FREE_NARRATION_RUNS: int = 10
    DAILY_FREE_NARRATION_PREVIEWS: int = 30
    COST_PACK_ASSISTANT: int = 0

    # HS256 cần khóa ít nhất 32 byte (RFC 7518 mục 3.2). Mật khẩu 15 ký tự theo NIST SP 800-63B-4
    # cho nơi chỉ đăng nhập bằng mật khẩu.
    _SECRET_MIN_LENGTHS: ClassVar[dict[str, int]] = {
        "SECRET_KEY": 32,
        "ADMIN_SESSION_SECRET_KEY": 32,
        "REMOTION_API_TOKEN": 32,
        "FIRST_ADMIN_PASSWORD": 15,
    }

    @property
    def is_local(self) -> bool:
        return self.APP_ENV in {"development", "test"}

    @model_validator(mode="after")
    def require_real_secrets(self) -> Self:
        if self.is_local:
            return self
        weak = [
            f"{name} (ít nhất {length} ký tự)"
            for name, length in self._SECRET_MIN_LENGTHS.items()
            if getattr(self, name) == type(self).model_fields[name].default
            or len(getattr(self, name).strip()) < length
        ]
        if weak:
            raise ValueError(
                f"Các biến sau còn để mặc định hoặc quá ngắn: {', '.join(weak)}. "
                "Tạo giá trị mới bằng lệnh: openssl rand -hex 32"
            )
        if self.ADMIN_SESSION_SECRET_KEY == self.SECRET_KEY:
            raise ValueError("ADMIN_SESSION_SECRET_KEY phải khác SECRET_KEY.")
        return self

    @property
    def effective_llm_api_key(self) -> str:
        return self.LLM_API_KEY or "not-needed"

    @property
    def llm_request_options(self) -> dict[str, Any]:
        """Tham số thêm vào mỗi lần gọi LLM. OCR không dùng vì có thể chạy model khác."""
        options: dict[str, Any] = {"max_tokens": self.LLM_MAX_OUTPUT_TOKENS}
        if self.LLM_REASONING_EFFORT:
            options["reasoning_effort"] = self.LLM_REASONING_EFFORT
        return options

    @property
    def effective_image_api_key(self) -> str:
        """Dùng chung khóa LLM khi cùng nhà cung cấp, không gửi khóa sang nơi khác."""
        same_provider = self.IMAGE_GEN_BASE_URL.rstrip("/") == self.LLM_BASE_URL.rstrip("/")
        return self.IMAGE_GEN_API_KEY or (self.LLM_API_KEY if same_provider else "")

    @property
    def effective_tts_api_key(self) -> str:
        return self.TTS_API_KEY or self.RUNPOD_API_KEY

    @property
    def effective_ocr_base_url(self) -> str:
        return self.OCR_BASE_URL or self.LLM_BASE_URL

    @property
    def effective_ocr_api_key(self) -> str:
        if self.OCR_PROVIDER == "runpod_queue":
            return self.OCR_API_KEY or self.RUNPOD_API_KEY
        return self.OCR_API_KEY or self.LLM_API_KEY or "not-needed"

    @property
    def effective_ocr_model(self) -> str:
        return self.OCR_MODEL or self.LLM_MODEL

    @property
    def ocr_starts_cold(self) -> bool:
        """Máy GPU đọc chữ có thể đang ngủ, chờ nó dậy lâu hơn mức trình duyệt chịu được."""
        return self.OCR_PROVIDER == "runpod_queue" and not self.OCR_MOCK_MODE

    def ocr_request_options(self, *, max_tokens: int) -> dict[str, Any]:
        """Tham số cho LLM đọc ảnh. Chép chữ không cần "suy nghĩ", và để model này suy nghĩ thì có
        trang nó viết mãi tới 131.072 token rồi trả rỗng.

        Chỉ gửi reasoning_effort khi biết nhà cung cấp hiểu nó: OCR dùng chung LLM chính và
        LLM_REASONING_EFFORT đang được đặt.
        """
        options: dict[str, Any] = {"max_tokens": max_tokens}
        shares_llm = not (self.OCR_BASE_URL or self.OCR_MODEL)
        if shares_llm and self.LLM_REASONING_EFFORT:
            options["reasoning_effort"] = "none"
        return options

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                return json.loads(v)
            return [item.strip() for item in v.split(",") if item.strip()]
        return v


    @model_validator(mode="after")
    def check_ocr_endpoint(self) -> Self:
        if self.ocr_starts_cold and not self.OCR_BASE_URL:
            raise ValueError("OCR_PROVIDER=runpod_queue cần OCR_BASE_URL của endpoint đọc chữ.")
        return self

    @model_validator(mode="after")
    def check_private_bucket(self) -> Self:
        if self.STORAGE_BACKEND == "s3" and self.S3_PRIVATE_BUCKET_NAME == self.S3_BUCKET_NAME:
            raise ValueError(
                "S3_PRIVATE_BUCKET_NAME phải khác S3_BUCKET_NAME, nếu không video và tài liệu gốc "
                "sẽ nằm trong kho công khai."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
