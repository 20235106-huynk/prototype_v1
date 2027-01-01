"""Test tiêu chuẩn đầu vào, đầu ra theo gói môn (PR-FLOW-13)."""

import json
import unicodedata
import uuid

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.auth.models import User
from app.domains.lectures.models import CustomSubjectPack
from app.domains.lectures.pack_assistant import PackAssistantService
from app.domains.lectures.packs import BUILTIN_SUBJECT_PACKS, resolve_subject_pack
from app.domains.lectures.standards_check import (
    AI_QUESTION_ISSUE,
    SLIDE_NUMBER_ISSUE,
    LessonActivity,
    SubjectStandards,
    choose_lesson_structure,
    find_missing_inputs,
    find_missing_outputs,
    load_default_standards,
    mark_ai_questions,
    mark_slide_numbers,
)
from app.media.slide_spec import SlideDeckSpec, SlideSpec, visible_text
from tests.conftest import auth_headers

# Chép từ bảng spec/05 mục 3.3: (đầu vào nên có, đầu ra phải có).
SPEC_TABLE = {
    "general": (
        ["Nội dung bài", "khái niệm chính"],
        ["Mục tiêu", "kiến thức chính", "câu hỏi củng cố", "tóm tắt"],
    ),
    "stem_math_physics": (
        ["Định nghĩa hoặc định lý", "công thức", "ví dụ có lời giải", "bài tập"],
        [
            "Điều kiện áp dụng",
            "giải nghĩa ký hiệu và đơn vị",
            "ít nhất một bài giải từng bước",
            "bài tự luyện",
        ],
    ),
    "natural_sciences": (
        [
            "Khái niệm hoặc hiện tượng",
            "sơ đồ/hình ảnh hoặc số liệu quan sát",
            "câu hỏi vận dụng",
        ],
        [
            "Mô tả cấu tạo hoặc cơ chế/quá trình",
            "phân tích mối liên hệ thực tế",
            "câu hỏi củng cố",
            "tóm tắt",
        ],
    ),
    "computer_science": (
        ["Đề bài", "đoạn code hoặc thuật toán", "dữ liệu vào/ra mẫu"],
        ["Bài toán", "giải thích code", "một lần chạy thử", "bài thực hành"],
    ),
    "literature_history": (
        [
            "Văn bản/đoạn trích hoặc tư liệu sự kiện có mốc thời gian",
            "câu hỏi tìm hiểu bài",
        ],
        [
            "Bối cảnh",
            "trích dẫn dẫn chứng nguyên văn từ tài liệu",
            "phân tích nội dung/ý nghĩa",
            "câu hỏi suy ngẫm",
        ],
    ),
    "humanities_business": (
        [
            "Tình huống hoặc bối cảnh",
            "tư liệu/quy định hoặc số liệu có nguồn",
            "câu hỏi thảo luận",
        ],
        [
            "Khung khái niệm/quy định",
            "phân tích tình huống có dẫn chứng",
            "câu hỏi thảo luận",
            "kết luận",
        ],
    ),
    "languages": (
        ["Từ vựng hoặc cấu trúc mục tiêu", "bài đọc hoặc hội thoại mẫu"],
        ["Từ hoặc cấu trúc kèm ví dụ", "luyện tập có kiểm soát", "hoạt động giao tiếp"],
    ),
}

GENERAL = BUILTIN_SUBJECT_PACKS["general"].standards
STEM = BUILTIN_SUBJECT_PACKS["stem_math_physics"].standards


def _deck(*slides: dict) -> SlideDeckSpec:
    return SlideDeckSpec(
        deck_title="Bài",
        slides=[SlideSpec(slide_number=i, **s) for i, s in enumerate(slides, 1)],
    )


def _pack_body(**extra) -> dict:
    return {
        "name": "Địa lí địa phương",
        "pedagogical_framework": "5E",
        "competency_standards": ["Hiểu bài"],
        "slide_blueprint_rules": "Mở đầu rồi tới kiến thức mới.",
        "teacher_style_guidelines": "Trình bày ngắn gọn, rõ ràng.",
        "preferred_layouts": ["title", "bullets"],
        "critic_rubric": ["Bám tài liệu"],
        **extra,
    }


# --- Dữ liệu mặc định ---------------------------------------------------------------------------


def test_defaults_match_spec_table() -> None:
    assert set(BUILTIN_SUBJECT_PACKS) == set(SPEC_TABLE)
    for slug, (inputs, outputs) in SPEC_TABLE.items():
        standards = BUILTIN_SUBJECT_PACKS[slug].standards
        for items, expected in (
            (standards.required_inputs, inputs),
            (standards.required_outputs, outputs),
        ):
            assert [i.label.casefold() for i in items] == [e.casefold() for e in expected], slug
        shares = [a.time_share for a in standards.lesson_structure]
        assert sum(shares) == pytest.approx(1.0), slug
        assert [a.activity for a in standards.lesson_structure] == [
            "opening",
            "knowledge",
            "practice",
            "application",
        ]
        assert all(a.label for a in standards.lesson_structure)

    assert [a.time_share for a in GENERAL.lesson_structure] == [0.10, 0.50, 0.25, 0.15]
    assert len(STEM.figure_kinds) == 10
    assert all(
        not p.standards.figure_kinds
        for slug, p in BUILTIN_SUBJECT_PACKS.items()
        if slug != "stem_math_physics"
    )


def test_broken_defaults_file_fails_loudly(tmp_path) -> None:
    path = tmp_path / "defaults.json"
    path.write_text(json.dumps({"general": {"required_input": []}}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_default_standards(path)


def test_time_share_over_one_is_rejected() -> None:
    half = {"activity": "knowledge", "time_share": 0.6}
    with pytest.raises(ValueError):
        SubjectStandards(lesson_structure=[half, half])


def test_choose_lesson_structure_order() -> None:
    curriculum = [LessonActivity(activity="practice", time_share=1.0)]
    assert choose_lesson_structure(curriculum, STEM, GENERAL) == curriculum
    assert choose_lesson_structure([], STEM, GENERAL) == STEM.lesson_structure
    assert choose_lesson_structure(None, SubjectStandards(), GENERAL) == GENERAL.lesson_structure
    assert choose_lesson_structure(None, None, GENERAL) == GENERAL.lesson_structure


# --- Kiểm tra đầu vào, đầu ra -------------------------------------------------------------------


def test_math_inputs() -> None:
    material = (
        "Định lí Pytago: trong tam giác vuông, bình phương cạnh huyền bằng tổng.\n"
        "a = 3, b = 4.\nVí dụ 1. Tính cạnh huyền. Lời giải: c = 5.\nBÀI TẬP cuối bài."
    )
    assert find_missing_inputs(STEM, material) == []
    assert find_missing_inputs(STEM, "Định nghĩa tam giác vuông là tam giác có góc vuông.") == [
        "Công thức",
        "Ví dụ có lời giải",
        "Bài tập",
    ]


def test_general_inputs() -> None:
    assert find_missing_inputs(GENERAL, "Bài 3. Khái niệm quang hợp.") == []
    assert find_missing_inputs(GENERAL, "Danh sách lớp 10A1.") == [
        "Nội dung bài",
        "Khái niệm chính",
    ]


def test_math_outputs() -> None:
    deck = _deck(
        {"title": "Điều kiện áp dụng", "bullets": ["Trong đó a, b là cạnh góc vuông (đơn vị cm)"]},
        {"title": "Giải mẫu", "left_column": ["Bước 1: bình phương hai cạnh"]},
        {"title": "Luyện tập", "right_column": ["Tính cạnh huyền"]},
    )
    assert find_missing_outputs(STEM, deck) == []
    assert find_missing_outputs(STEM, _deck({"title": "Định lí Pytago"})) == [
        i.label for i in STEM.required_outputs
    ]


def test_general_outputs_ignore_hidden_text() -> None:
    complete = _deck(
        {"title": "Mục tiêu bài học"},
        {"title": "Kiến thức trọng tâm"},
        {"title": "Em hãy nghĩ", "callout": "Cây thở bằng gì?"},
        {"title": "Tổng kết"},
    )
    assert find_missing_outputs(GENERAL, complete) == []

    hidden = _deck(
        {
            "title": "Quang hợp",
            "speaker_notes": "Mục tiêu, kiến thức, tóm tắt. Hỏi: vì sao?",
            "narration_script": "Tóm tắt lại, các em hiểu chưa?",
        }
    )
    assert find_missing_outputs(GENERAL, hidden) == [i.label for i in GENERAL.required_outputs]


def test_phrase_matching_rules() -> None:
    standards = SubjectStandards(required_inputs=["Ví dụ", "Sơ đồ/biểu đồ hoặc bảng số"])
    assert [i.keywords for i in standards.required_inputs] == [[], []]
    # "ví dụng" và "thí dụ" không được tính là "ví dụ"; bỏ dấu cũng không khớp.
    assert find_missing_inputs(standards, "ví dụng, thí dụ, vi du") == [
        "Ví dụ",
        "Sơ đồ/biểu đồ hoặc bảng số",
    ]
    # Chữ NFD, viết hoa và xuống dòng giữa hai tiếng vẫn khớp; chỉ cần một cụm của nhãn.
    nfd = unicodedata.normalize("NFD", "VÍ\n  DỤ và bảng số")
    assert find_missing_inputs(standards, nfd) == []


@pytest.mark.parametrize(
    ("signal", "text", "found"),
    [
        ("formula", "Vận tốc $v$ của vật", True),
        ("formula", "\\frac{1}{2}", True),
        ("formula", "Ta có F = ma", True),
        ("formula", "Giá trị = rất lớn", False),
        ("code", "```\nprint(1)\n```", True),
        ("code", "def tong(a, b):", True),
        ("code", "printf(x);", True),
        ("code", "Nhập khẩu (import) hàng hóa trong nước;", False),
        ("question", "Vì sao?", True),
        ("image", "Xem hình bên.", False),
    ],
)
def test_material_signals(signal: str, text: str, found: bool) -> None:
    item = {"label": "X", "keywords": ["không-có"], "signal": signal}
    standards = SubjectStandards(required_inputs=[item])
    assert find_missing_inputs(standards, text) == ([] if found else ["X"])


@pytest.mark.parametrize(
    ("signal", "slide"),
    [
        ("formula", {"formula_latex": "E=mc^2"}),
        ("code", {"code_block": "x"}),
        ("question", {"bullets": ["Sao?"]}),
        ("image", {"image_key": "a.png"}),
        ("image", {"image_prompt": "a cell"}),
    ],
)
def test_slide_signals(signal: str, slide: dict) -> None:
    item = {"label": "X", "keywords": ["không-có"], "signal": signal}
    standards = SubjectStandards(required_outputs=[item])
    assert find_missing_outputs(standards, _deck({"title": "T", **slide})) == []
    assert find_missing_outputs(standards, _deck({"title": "T"})) == ["X"]


def test_visible_text_skips_notes_and_hints() -> None:
    slide = SlideSpec(
        slide_number=1,
        title="T",
        subtitle="S",
        bullets=["B"],
        callout="C",
        speaker_notes="N",
        narration_script="R",
        image_hint="H",
    )
    assert visible_text(slide) == "T\nS\nB\nC"


# --- Câu hỏi do AI đặt --------------------------------------------------------------------------


def test_mark_ai_questions() -> None:
    source = "Quang hợp diễn ra ở đâu? Lá cây có diệp lục."
    deck = _deck(
        {"title": "T", "bullets": ["Câu hỏi 1: QUANG HỢP diễn ra ở đâu ?"]},
        {"title": "T", "speaker_notes": "Hỏi lớp: cây ăn gì?", "narration_script": "Vì sao?"},
        {"title": "T", "code_block": "a ? b : c", "formula_latex": "x = ?"},
        {"title": "T", "bullets": ["Lá có diệp lục. Vì sao lá màu xanh?"]},
    )
    for slide in deck.slides:
        slide.grounding_status = "grounded"
    mark_ai_questions(deck.slides, source)
    mark_ai_questions(deck.slides, source)

    assert [s.grounding_status for s in deck.slides] == ["grounded"] * 3 + ["needs_review"]
    assert [s.grounding_issues for s in deck.slides] == [[], [], [], [AI_QUESTION_ISSUE]]
    assert AI_QUESTION_ISSUE == "Câu hỏi do AI đặt, không có trong tài liệu"


def test_mark_slide_numbers() -> None:
    source = "Mở PowerPoint, chọn slide 3 rồi bấm F5."
    deck = _deck(
        {"title": "T", "callout": "Ví dụ 1 (sẽ giải ở Slide 4)"},
        {"title": "T", "speaker_notes": "Nhắc lại slide số 2."},
        {"title": "T", "bullets": ["Chọn slide 3"]},
        {"title": "Ví dụ 1 (1/2)", "bullets": ["Slide này có 4 ý"]},
    )
    for slide in deck.slides:
        slide.grounding_status = "grounded"
    mark_slide_numbers(deck.slides, source)
    mark_slide_numbers(deck.slides, source)

    assert [s.grounding_issues for s in deck.slides] == [[SLIDE_NUMBER_ISSUE]] * 2 + [[], []]
    assert [s.grounding_status for s in deck.slides] == ["needs_review"] * 2 + ["grounded"] * 2


# --- API ----------------------------------------------------------------------------------------


async def test_get_packs_returns_standards(client: httpx.AsyncClient) -> None:
    packs = {p["id"]: p for p in (await client.get("/api/v1/packs")).json()}
    assert packs["general"]["standards"] == GENERAL.model_dump(mode="json")


async def test_edit_standards_changes_check(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
) -> None:
    body = _pack_body(standards={"required_inputs": ["Bản đồ"]})
    created = await client.post("/api/v1/packs", json=body, headers=user_headers)
    assert created.status_code == 201
    slug = created.json()["id"]

    async def missing() -> list[str]:
        pack = await resolve_subject_pack(db_session, slug, normal_user.id)
        return find_missing_inputs(pack.standards, "Bản đồ sông ngòi.")

    assert await missing() == []

    body["standards"] = {"required_inputs": ["Bảng số liệu"]}
    updated = await client.put(f"/api/v1/packs/{slug}", json=body, headers=user_headers)
    assert updated.status_code == 200
    assert await missing() == ["Bảng số liệu"]

    # Web cũ không gửi standards thì tiêu chuẩn giữ nguyên.
    del body["standards"]
    kept = await client.put(f"/api/v1/packs/{slug}", json=body, headers=user_headers)
    assert [i["label"] for i in kept.json()["standards"]["required_inputs"]] == ["Bảng số liệu"]
    assert await missing() == ["Bảng số liệu"]


async def test_broken_standards_do_not_break_list(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    user_headers: dict[str, str],
) -> None:
    created = await client.post("/api/v1/packs", json=_pack_body(), headers=user_headers)
    slug = created.json()["id"]
    record = await db_session.scalar(
        select(CustomSubjectPack).where(CustomSubjectPack.slug == slug)
    )
    record.standards_json = {"lesson_structure": "hỏng"}
    await db_session.commit()

    listed = await client.get("/api/v1/packs", headers=user_headers)
    assert listed.status_code == 200
    pack = next(p for p in listed.json() if p["id"] == slug)
    assert pack["standards"] == SubjectStandards().model_dump(mode="json")


async def test_copy_builtin_pack(
    client: httpx.AsyncClient, user_headers: dict[str, str]
) -> None:
    response = await client.post("/api/v1/packs/stem_math_physics/copy", headers=user_headers)
    assert response.status_code == 201
    copy = response.json()
    assert copy["id"].startswith("custom-")
    assert copy["name"] == BUILTIN_SUBJECT_PACKS["stem_math_physics"].name + " (bản của tôi)"
    assert copy["source"] == "custom" and copy["is_owned"] and not copy["is_public"]
    assert copy["standards"] == STEM.model_dump(mode="json")

    # Bản chép sửa được và lưu lại được nguyên vẹn.
    saved = await client.put(f"/api/v1/packs/{copy['id']}", json=copy, headers=user_headers)
    assert saved.status_code == 200


async def test_copy_visibility(
    client: httpx.AsyncClient,
    user_headers: dict[str, str],
    admin_user: User,
    db_session: AsyncSession,
) -> None:
    other = User(email=f"{uuid.uuid4()}@example.com", hashed_password="x", credit_balance=0)
    db_session.add(other)
    await db_session.commit()

    body = _pack_body(name="N" * 140, standards={"required_inputs": ["Bản đồ"]})
    private = await client.post("/api/v1/packs", json=body, headers=auth_headers(other))
    slug = private.json()["id"]

    for missing_slug in (slug, "custom-khong-co"):
        url = f"/api/v1/packs/{missing_slug}/copy"
        assert (await client.post(url, headers=user_headers)).status_code == 404

    # Chủ gói chép được, tên bị cắt để vẫn giữ hậu tố.
    mine = await client.post(f"/api/v1/packs/{slug}/copy", headers=auth_headers(other))
    assert len(mine.json()["name"]) == 140
    assert mine.json()["name"].endswith(" (bản của tôi)")

    body["is_public"] = True
    public = await client.post("/api/v1/packs", json=body, headers=auth_headers(admin_user))
    copied = await client.post(
        f"/api/v1/packs/{public.json()['id']}/copy", headers=user_headers
    )
    assert copied.status_code == 201
    assert not copied.json()["is_public"]
    assert copied.json()["standards"]["required_inputs"][0]["label"] == "Bản đồ"


def test_assistant_draft_standards() -> None:
    draft = _pack_body(standards={"lesson_structure": [{"activity": "warmup", "time_share": 1}]})
    parsed = PackAssistantService._parse_draft(json.dumps(draft))
    assert parsed.standards is None and parsed.name == draft["name"]


async def test_mock_draft_has_general_standards(
    client: httpx.AsyncClient, user_headers: dict[str, str]
) -> None:
    response = await client.post(
        "/api/v1/packs/generate-draft", json={"subject_name": "Dược lý"}, headers=user_headers
    )
    assert response.json()["standards"] == GENERAL.model_dump(mode="json")
