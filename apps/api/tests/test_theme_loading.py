"""Màu slide phải đọc được cả trong monorepo lẫn trong container (PR-CORE-06)."""

from pathlib import Path

from app.media import slide_spec


def test_finds_shared_themes_in_monorepo():
    shared_json = slide_spec._find_shared_themes(Path(slide_spec.__file__).resolve())

    assert shared_json is not None
    assert shared_json.name == "themes.json"


def test_uses_fallback_themes_in_container(tmp_path):
    # Trong container, code nằm ở /app/app/media và không có thư mục packages/.
    container_file = tmp_path / "app" / "app" / "media" / "slide_spec.py"

    themes = slide_spec._load_theme_presets(container_file)

    assert set(themes) == set(slide_spec._FALLBACK_THEMES)
