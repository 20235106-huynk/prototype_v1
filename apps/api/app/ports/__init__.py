"""Cổng để gói môn cắm vào core. Gói môn chỉ import từ đây (spec/decisions/008)."""

from app.ports.contract import (
    PORTS_VERSION,
    Activity,
    BlockModule,
    Chapter,
    Choice,
    Issue,
    LessonType,
    PackContext,
    PackOption,
    PromptAddition,
    SourceText,
    SubjectHooks,
    SubjectManifest,
    SubjectModule,
)

__all__ = [
    "PORTS_VERSION",
    "Activity",
    "BlockModule",
    "Chapter",
    "Choice",
    "Issue",
    "LessonType",
    "PackContext",
    "PackOption",
    "PromptAddition",
    "SourceText",
    "SubjectHooks",
    "SubjectManifest",
    "SubjectModule",
]
