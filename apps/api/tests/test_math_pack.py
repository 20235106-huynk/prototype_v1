"""Gói Toán cắm qua cổng: hiện trong danh sách môn, đổi lệnh cho AI, báo chỗ cần xem lại."""

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS, resolve_subject_pack
from app.media.slide_spec import SlideSpec
from app.ports import Chapter, Issue, PackContext, SourceText, SubjectModule
from app.ports.registry import PortError, build_registry, installed
from tests.test_ports import manifest

SOURCE = SourceText("Hàm số bậc hai có dạng y = ax² + bx + c.", ("sec_01",))
KNOWLEDGE = Chapter(index=2, title="Hàm số bậc hai", activity="knowledge", minutes=18)
PRACTICE = Chapter(index=3, title="Luyện tập", activity="practice", minutes=16)


def math() -> SubjectModule:
    return installed().subjects["math"]


def ctx(lesson_type: str = "new_lesson", **options) -> PackContext:
    return PackContext(
        title="Hàm số bậc hai", grade_level="Lớp 10", lesson_type_id=lesson_type, options=options
    )


def prompts(context: PackContext) -> str:
    """Mọi chữ gói thêm vào lệnh trong cả bài."""
    hooks = math().hooks
    parts = [hooks.before_outline(context, "sec_01 Hàm số bậc hai")]
    parts += [hooks.chapter_prompt(context, chapter, SOURCE) for chapter in (KNOWLEDGE, PRACTICE)]
    return "\n".join(part.text for part in parts)


def check(*elements: dict, chapter: Chapter = KNOWLEDGE, **fields) -> list[Issue]:
    slide = SlideSpec.model_validate(
        {"slide_number": 1, "title": "Công thức", "elements": list(elements), **fields}
    )
    return math().hooks.after_chapter(ctx(), chapter, [slide], SOURCE)


def legend(formula: str, *symbols: str) -> dict:
    items = [{"symbol": s, "meaning": f"nghĩa của {s}"} for s in symbols]
    return {"type": "formula_legend", "formula_latex": formula, "items": items}


# --- Danh sách môn -------------------------------------------------------------------------------


async def test_math_is_a_subject_and_old_packs_stay(client: httpx.AsyncClient):
    packs = {p["id"]: p for p in (await client.get("/api/v1/packs")).json()}
    assert set(BUILTIN_SUBJECT_PACKS) <= set(packs)
    pack = packs["math"]
    assert pack["name"] == "Toán" and pack["source"] == "builtin"
    assert [t["label"] for t in pack["lesson_types"]] == [
        "Bài mới",
        "Luyện tập",
        "Ôn tập",
        "Trải nghiệm",
    ]
    assert [o["label"] for o in pack["options"]] == [
        "Số bài tập",
        "Lời giải mẫu",
        "Nhắc lỗi hay sai",
    ]
    assert len(pack["competency_standards"]) == 5
    assert "step_derivation" in pack["preferred_elements"]


async def test_teaching_reaches_the_core(db_session: AsyncSession):
    pack = await resolve_subject_pack(db_session, "math")
    assert pack.id == "math" and pack.pedagogical_framework == math().manifest.teaching.framework
    assert pack.default_theme.name == "stem_blueprint"
    assert set(pack.standards.figure_kinds) == {
        "function_graph",
        "variation_table",
        "geometry_2d",
        "solid_geometry",
        "data_chart",
    }
    # Chưa chọn loại tiết thì theo loại đầu tiên.
    first = math().manifest.lesson_types[0]
    assert [a.label for a in pack.standards.lesson_structure] == [a.label for a in first.activities]
    assert pack.standards.required_inputs and pack.standards.required_outputs


async def test_lecture_can_use_math(client: httpx.AsyncClient, user_headers: dict):
    body = {
        "title": "Hàm số bậc hai",
        "subject_pack": "math",
        "lesson_type_id": "practice",
        "pack_options": {"exercises": 6, "worked_solution": "hint", "pitfalls": False},
    }
    created = await client.post("/api/v1/lectures", headers=user_headers, json=body)
    assert created.status_code == 201, created.text


async def test_nobody_can_edit_or_delete_an_installed_pack(
    client: httpx.AsyncClient, admin_headers: dict
):
    deleted = await client.delete("/api/v1/packs/math", headers=admin_headers)
    old = await client.delete("/api/v1/packs/general", headers=admin_headers)
    assert deleted.status_code == old.status_code and deleted.status_code >= 400


@pytest.mark.parametrize(
    "change",
    [
        {"preferred_elements": ["khong_co"]},
        {"figure_kinds": ["khong_co"]},
        {"preferred_layouts": ["khong_co"]},
        {"default_theme": "khong_co"},
        {"background_motif": "khong_co"},
    ],
)
def test_wrong_names_in_teaching_are_caught_at_startup(change: dict):
    teaching = manifest().teaching.model_dump(mode="json") | change
    with pytest.raises(PortError):
        build_registry([SubjectModule(manifest(teaching=teaching))])


# --- Lệnh cho AI ---------------------------------------------------------------------------------


def test_every_lesson_type_changes_the_prompt():
    texts = {t.id: prompts(ctx(t.id)) for t in math().manifest.lesson_types}
    assert all(texts.values()) and len(set(texts.values())) == 4


def test_every_option_changes_the_prompt():
    default = prompts(ctx())
    assert "7 bài tập" in prompts(ctx(exercises=7))
    assert "bài tập" not in default or "7 bài tập" not in default
    assert prompts(ctx(worked_solution="hint")) != default
    assert prompts(ctx(worked_solution="steps")) == default
    assert "pitfall_alert" in default
    assert "pitfall_alert" not in prompts(ctx(pitfalls=False))


def test_no_exercises_means_none():
    assert "0 bài tập" not in prompts(ctx(exercises=0))
    assert prompts(ctx(exercises=0)) != prompts(ctx())


# --- Chỗ cần xem lại -----------------------------------------------------------------------------


def test_symbol_without_a_meaning_is_reported():
    [issue] = check(legend("S = \\pi r^2", "S"))
    assert issue.index == 0 and "r" in issue.message


@pytest.mark.parametrize(
    "element",
    [
        legend("S = \\pi r^2", "S", "r"),
        legend("y = ax^2 + bx + c", "y", "a, b, c", "x"),
        legend("\\Delta = b^2 - 4ac", "\\Delta", "a", "b", "c"),
        legend("\\sin^2 \\alpha + \\cos^2 \\alpha = 1", "\\alpha"),
        legend("v_{tb} = \\frac{s}{t}", "v_{tb}", "$s$", "$t$ (t > 0)"),
        legend("S_{ABC} = \\frac{1}{2} AB \\cdot h", "S_{ABC}", "AB", "h"),
    ],
)
def test_explained_formulas_are_quiet(element: dict):
    assert check(element) == []


@pytest.mark.parametrize(
    "formula",
    ["y = \\frac{1}{x - 2}", "y = \\sqrt{x + 3}", "y = \\log_2 (x - 1)", "y = \\ln x"],
)
def test_missing_condition_is_reported(formula: str):
    [issue] = check(formula_latex=formula)
    assert issue.index == 0 and "điều kiện" in issue.message.lower()


@pytest.mark.parametrize(
    "fields",
    [
        {"formula_latex": "y = \\frac{1}{x - 2}", "bullets": ["Điều kiện: x ≠ 2"]},
        {"formula_latex": "y = \\frac{1}{x - 2}", "bullets": ["Tập xác định $D = R$ bỏ 2"]},
        {"formula_latex": "y = \\frac{1}{x - 2}, x \\neq 2"},
        {"formula_latex": "y = \\sqrt{x}", "callout": "Chỉ xét $x \\ge 0$"},
        {"formula_latex": "S = \\frac{1}{2} a h"},
        {"formula_latex": "x = \\sqrt{2}"},
        {"formula_latex": "y = ax^2 + bx + c"},
    ],
)
def test_no_false_alarm_about_conditions(fields: dict):
    assert check(**fields) == []


def test_condition_on_another_slide_of_the_chapter_counts():
    slides = [
        SlideSpec(slide_number=1, title="Tập xác định", bullets=["Điều kiện: x ≠ 2"]),
        SlideSpec(slide_number=2, title="Đồ thị", formula_latex="y = \\frac{1}{x - 2}"),
    ]
    assert math().hooks.after_chapter(ctx(), KNOWLEDGE, slides, SOURCE) == []
