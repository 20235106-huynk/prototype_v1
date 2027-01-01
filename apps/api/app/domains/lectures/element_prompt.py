"""Khối chuyên môn lúc soạn slide: phần thêm vào prompt và lọc kết quả AI trả về (spec/04 mục 2).

Ví dụ viết ngắn gọn bằng tay: đổ JSON schema cả 19 khối vào prompt sẽ rất dài và tốn token.
"""

import json
from typing import Any, get_args

from app.media.slide_spec import (
    BloomLevel,
    SlideElement,
    UnknownElement,
    all_element_types,
    keep_valid_elements,
)

MAX_AI_ELEMENTS = 2

_BLOOM_LEVELS = frozenset(get_args(BloomLevel))

# Loại khối → (công dụng ngắn, ví dụ JSON hợp lệ). Sửa slide_spec.py thì sửa cả ở đây.
ELEMENT_GUIDE: dict[str, tuple[str, dict[str, Any]]] = {
    "theorem_box": (
        "khung định lý/định nghĩa/định luật tách giả thiết và kết luận",
        {
            "type": "theorem_box",
            "kind": "law",
            "title": "Định luật I Newton",
            "hypothesis": "Hợp lực tác dụng lên vật bằng 0",
            "conclusion": "Khi $a = 0$ thì vật đứng yên hoặc chuyển động thẳng đều",
        },
    ),
    "formula_legend": (
        "công thức nổi bật kèm bảng giải nghĩa ký hiệu và đơn vị",
        {
            "type": "formula_legend",
            "formula_latex": "F = ma",
            "items": [{"symbol": "F", "meaning": "Lực tác dụng", "unit": "N"}],
        },
    ),
    "step_derivation": (
        "chuỗi bước biến đổi hoặc giải mẫu từng bước",
        {
            "type": "step_derivation",
            "steps": [
                {"expression": "2x = 4", "is_latex": True, "note": "Chia hai vế cho 2"},
                {"expression": "x = 2", "is_latex": True},
            ],
        },
    ),
    "pitfall_alert": (
        "cảnh báo lỗi sai thường gặp và cách khắc phục",
        {
            "type": "pitfall_alert",
            "title": "Đổi đơn vị",
            "mistake": "Thay trực tiếp vận tốc km/h vào công thức SI",
            "fix": "Đổi về m/s trước khi tính",
            "severity": "warning",
        },
    ),
    "code_spotlight": (
        "khung mã nguồn có tô sáng dòng trọng tâm (1-indexed)",
        {
            "type": "code_spotlight",
            "code": "def tong(a):\n    return sum(a)",
            "language": "python",
            "highlight_lines": [2],
        },
    ),
    "io_trace": (
        "hộp đối chiếu đầu vào và kết quả đầu ra khi chạy thử",
        {
            "type": "io_trace",
            "input": "[1, 2, 3]",
            "output": "6",
            "note": "Cộng dồn các phần tử",
        },
    ),
    "flow_diagram": (
        "sơ đồ luồng hoặc kiến trúc gồm 3-5 nút nối mũi tên",
        {
            "type": "flow_diagram",
            "nodes": [
                {"id": "a", "label": "Nhập"},
                {"id": "b", "label": "Xử lý"},
                {"id": "c", "label": "Xuất"},
            ],
            "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}],
        },
    ),
    "complexity_chips": (
        "nhãn độ phức tạp thời gian/bộ nhớ kèm ưu điểm và đánh đổi",
        {
            "type": "complexity_chips",
            "time_complexity": "O(n)",
            "space_complexity": "O(1)",
            "pros": ["Duyệt một lần"],
            "tradeoffs": ["Cần mảng đã sắp xếp"],
        },
    ),
    "stat_cards": (
        "cụm 2-3 thẻ số liệu hoặc mốc nổi bật kèm nguồn",
        {
            "type": "stat_cards",
            "items": [
                {"value": "+18.5%", "label": "Tăng trưởng", "source": "sec_01"},
                {"value": "1986", "label": "Mốc đổi mới"},
            ],
        },
    ),
    "timeline_strip": (
        "trục thời gian hoặc chuỗi giai đoạn nối tiếp",
        {
            "type": "timeline_strip",
            "milestones": [
                {"period": "1986", "title": "Đổi mới"},
                {"period": "1995", "title": "Gia nhập ASEAN"},
            ],
        },
    ),
    "cause_effect_matrix": (
        "bảng hai vế nguyên nhân - hệ quả hoặc đối chiếu hai góc nhìn",
        {
            "type": "cause_effect_matrix",
            "mode": "cause_effect",
            "left_title": "Nguyên nhân",
            "right_title": "Hệ quả",
            "rows": [{"left": "Cung giảm", "right": "Giá tăng"}],
        },
    ),
    "source_quote": (
        "trích dẫn nguyên văn tác phẩm hoặc điều khoản kèm mã nguồn",
        {
            "type": "source_quote",
            "quote": "Mọi người đều bình đẳng trước pháp luật.",
            "attribution": "Hiến pháp",
            "source_section_id": "sec_01",
        },
    ),
    "vocab_card": (
        "thẻ từ vựng gồm từ loại, phiên âm IPA, nghĩa và ví dụ",
        {
            "type": "vocab_card",
            "items": [
                {
                    "term": "leaf",
                    "part_of_speech": "n",
                    "ipa": "/liːf/",
                    "meaning": "lá cây",
                    "example": "A green leaf.",
                }
            ],
        },
    ),
    "grammar_pattern": (
        "thanh ghép các khối cấu trúc câu ngữ pháp",
        {
            "type": "grammar_pattern",
            "slots": [
                {"text": "S", "role": "Chủ ngữ"},
                {"text": "have/has + V3", "role": "Động từ", "highlight": True},
            ],
            "example": "She has finished.",
        },
    ),
    "dialogue_bubbles": (
        "hội thoại phân vai giữa các nhân vật",
        {
            "type": "dialogue_bubbles",
            "turns": [
                {"speaker": "A", "text": "Hello, nice to meet you."},
                {"speaker": "B", "text": "Nice to meet you too."},
            ],
        },
    ),
    "error_correction_pair": (
        "đối chiếu câu sai thường gặp và câu đúng kèm giải thích",
        {
            "type": "error_correction_pair",
            "pairs": [
                {
                    "incorrect": "He go to school.",
                    "correct": "He goes to school.",
                    "explanation": "Ngôi thứ 3 số ít thêm -es",
                }
            ],
        },
    ),
    "objective_list": (
        "danh sách mục tiêu bài học gắn bậc Bloom",
        {
            "type": "objective_list",
            "items": [
                {"text": "Nêu được khái niệm", "bloom_level": "remember"},
                {"text": "Áp dụng giải bài tập", "bloom_level": "apply"},
            ],
        },
    ),
    "key_takeaways": (
        "thẻ tóm tắt ý chốt cần nhớ",
        {
            "type": "key_takeaways",
            "items": ["Nắm vững khái niệm cốt lõi", "Kiểm tra đơn vị trước khi kết luận"],
        },
    ),
    "mini_quiz": (
        "câu hỏi tự kiểm tra nhanh 3-4 đáp án kèm giải thích",
        {
            "type": "mini_quiz",
            "question": "Chọn đơn vị của lực trong hệ SI",
            "options": ["N", "J", "W"],
            "correct_index": 0,
            "explanation": "Lực đo bằng Newton (N).",
        },
    ),
}

ELEMENT_DESCRIPTIONS: dict[str, str] = {kind: desc for kind, (desc, _) in ELEMENT_GUIDE.items()}
ELEMENT_EXAMPLES: dict[str, dict[str, Any]] = {
    kind: example for kind, (_, example) in ELEMENT_GUIDE.items()
}


def element_rule(names: list[str]) -> str:
    """Đoạn thêm vào prompt soạn chương. Gói không có khối hợp lệ nào thì trả chuỗi rỗng."""
    from app.ports.registry import installed

    pack_blocks = installed().blocks
    lines: list[str] = []
    for name in dict.fromkeys(names):
        if name in ELEMENT_GUIDE:
            example_json = json.dumps(ELEMENT_EXAMPLES[name], ensure_ascii=False)
            lines.append(f"* {name}: {ELEMENT_DESCRIPTIONS[name]}. Ví dụ: {example_json}")
        elif name in pack_blocks:
            block = pack_blocks[name]
            example_json = json.dumps(dict(block.prompt_example), ensure_ascii=False)
            doc = (block.model.__doc__ or "").strip().splitlines()
            desc = f": {doc[0]}" if doc else ""
            lines.append(f"* {name}{desc}. Ví dụ: {example_json}")
    if not lines:
        return ""
    return (
        f"- Khi nội dung phù hợp, có thể thêm trường `elements` (tối đa {MAX_AI_ELEMENTS} khối "
        "một slide, đúng mẫu bên dưới). Không dùng ở bố cục title, two_column, visual_focus; "
        "không chép lại ý đã có trong `bullets`; mọi nội dung chỉ lấy từ tài liệu.\n"
        "- Đừng dồn nhiều thứ vào một slide, chữ sẽ bị thu nhỏ: slide có lời giải từng bước thì "
        "không thêm khối khác; khối đã có công thức thì để trống `formula_latex` của slide.\n"
        "- Công thức trong khối: các trường `*_latex`, ký hiệu trong bảng giải nghĩa và `step` có "
        "`is_latex: true` ghi LaTeX thuần không kèm `$`; câu chữ của nhóm Toán và nhóm dùng chung "
        "thì kẹp công thức trong `$...$` (dấu đô la thật viết `\\$`); các trường còn lại viết chữ "
        "thường. Trường `source_section_id` chỉ lấy mã nguồn đã cho.\n"
        + "\n".join(lines)
        + "\n"
    )


def filter_ai_elements(raw: Any) -> list[SlideElement]:
    """Lọc mảng elements do AI trả về: bỏ nhãn Bloom lạ, bỏ khối sai/lạ và cắt còn MAX_AI_ELEMENTS."""
    if not isinstance(raw, list):
        return []
    allowed = all_element_types()
    cleaned: list[Any] = []
    for item in raw:
        # AI không được tạo UnknownElement (tên khối của gói chưa cắm).
        if isinstance(item, dict) and item.get("type") not in allowed:
            continue
        if isinstance(item, UnknownElement):
            continue
        if (
            isinstance(item, dict)
            and item.get("type") == "objective_list"
            and isinstance(item.get("items"), list)
        ):
            items = [
                {k: v for k, v in entry.items() if k != "bloom_level"}
                if isinstance(entry, dict)
                and "bloom_level" in entry
                and entry["bloom_level"] not in _BLOOM_LEVELS
                else entry
                for entry in item["items"]
            ]
            cleaned.append({**item, "items": items})
        else:
            cleaned.append(item)
    kept = [el for el in keep_valid_elements(cleaned) if not isinstance(el, UnknownElement)]
    return kept[:MAX_AI_ELEMENTS]
