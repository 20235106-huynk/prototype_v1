"""Gói môn Ngữ văn cắm qua cổng của core."""

from pathlib import Path

from app.ports import SubjectManifest, SubjectModule
from lecture_packs.literature.blocks import BLOCKS
from lecture_packs.literature.hooks import LiteratureHooks

_MANIFEST = SubjectManifest.model_validate_json(
    (Path(__file__).with_name("manifest.json")).read_text(encoding="utf-8")
)

MODULE = SubjectModule(manifest=_MANIFEST, hooks=LiteratureHooks(), blocks=BLOCKS)
