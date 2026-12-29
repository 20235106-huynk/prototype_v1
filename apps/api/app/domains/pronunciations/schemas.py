from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.domains.pronunciations.text import normalize_reading, normalize_term

MAX_TERM_LENGTH = 120
MAX_READING_LENGTH = 200
MAX_PRONUNCIATIONS_PER_USER = 500


class CreatePronunciationRequest(BaseModel):
    term: str
    reading: str | None = None

    @field_validator("term")
    @classmethod
    def validate_term(cls, value: str) -> str:
        cleaned = normalize_term(value)
        if not 1 <= len(cleaned) <= MAX_TERM_LENGTH:
            raise ValueError(f"Từ cần có độ dài từ 1 đến {MAX_TERM_LENGTH} ký tự.")
        return cleaned

    @field_validator("reading")
    @classmethod
    def validate_reading(cls, value: str | None) -> str | None:
        cleaned = normalize_reading(value)
        if cleaned is not None and len(cleaned) > MAX_READING_LENGTH:
            raise ValueError(f"Cách đọc không được vượt quá {MAX_READING_LENGTH} ký tự.")
        return cleaned


class UpdatePronunciationRequest(BaseModel):
    term: str | None = None
    reading: str | None = None

    @model_validator(mode="after")
    def validate_fields(self) -> "UpdatePronunciationRequest":
        if "term" in self.model_fields_set:
            if self.term is None:
                raise ValueError("Từ không được để trống.")
            cleaned_term = normalize_term(self.term)
            if not 1 <= len(cleaned_term) <= MAX_TERM_LENGTH:
                raise ValueError(f"Từ cần có độ dài từ 1 đến {MAX_TERM_LENGTH} ký tự.")
            self.term = cleaned_term

        if "reading" in self.model_fields_set:
            cleaned_reading = normalize_reading(self.reading)
            if cleaned_reading is not None and len(cleaned_reading) > MAX_READING_LENGTH:
                raise ValueError(f"Cách đọc không được vượt quá {MAX_READING_LENGTH} ký tự.")
            self.reading = cleaned_reading

        return self


class PronunciationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    term: str
    reading: str | None
    created_at: datetime
    updated_at: datetime
