"""Lệnh thêm cho AI và bước kiểm tra sau khi soạn của gói Toán."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from app.media.slide_spec import (
    FormulaLegendElement,
    FormulaSymbol,
    SlideSpec,
    visible_elements,
    visible_text,
)
from app.ports import (
    Chapter,
    Issue,
    PackContext,
    PromptAddition,
    SourceText,
    SubjectHooks,
)

_OPTION_LESSON_TYPES = frozenset({"new_lesson", "practice", "review"})

_OUTLINE_RULES: dict[str, str] = {
    "new_lesson": (
        "Tiết bài mới: bám tài liệu để lấy định nghĩa, định lí, công thức, ví dụ mẫu và "
        "bài tập theo mạch từ kiến thức mới sang luyện tập, vận dụng."
    ),
    "practice": (
        "Tiết luyện tập: nhắc ngắn công thức cần dùng có trong tài liệu, chọn ví dụ tiêu biểu "
        "để chữa mẫu rồi xếp bài tập theo dạng từ dễ đến khó."
    ),
    "review": (
        "Tiết ôn tập: hệ thống hóa khái niệm và công thức cốt lõi trong tài liệu, dành trọng "
        "tâm cho bài tập tổng hợp và chốt các lỗi hay mất điểm."
    ),
    "experience": (
        "Tiết trải nghiệm: lấy rõ nhiệm vụ, dụng cụ, các bước đo hoặc tính có trong tài liệu, "
        "bảng số liệu mẫu (nếu có) và yêu cầu báo cáo kết quả."
    ),
}

_CHAPTER_RULES: dict[str, dict[str, str]] = {
    "new_lesson": {
        "opening": "Mở đầu bằng tình huống hoặc câu hỏi gợi vấn đề có trong tài liệu.",
        "knowledge": (
            "Đưa định nghĩa, định lí vào theorem_box; tách công thức chính vào formula_legend "
            "kèm giải nghĩa đủ ký hiệu và điều kiện xác định nếu tài liệu có."
        ),
        "practice": "Lấy ví dụ mẫu và bài tập trong tài liệu, giữ nguyên dữ kiện số của đề.",
        "application": "Chọn bài toán thực tế hoặc câu hỏi vận dụng có trong tài liệu.",
    },
    "practice": {
        "opening": "Nhắc ngắn các công thức, tính chất cần dùng bằng khối formula_legend.",
        "knowledge": "Chữa mẫu 1-2 bài tiêu biểu trong tài liệu, chỉ rõ cách nhận dạng bài.",
        "practice": "Chia bài tập trong tài liệu theo từng dạng từ dễ đến khó, giữ nguyên số liệu.",
        "application": "Chốt các lỗi hay sai và cách tự kiểm tra lại kết quả.",
    },
    "review": {
        "opening": "Khởi động bằng câu hỏi ôn nhanh kiến thức trọng tâm của chương.",
        "knowledge": (
            "Hệ thống hóa các khái niệm, tính chất và công thức cốt lõi của chương có trong "
            "tài liệu bằng formula_legend."
        ),
        "practice": "Chọn bài tập tổng hợp nhiều dạng trong tài liệu, giữ nguyên đề.",
        "application": "Tổng kết ngắn các dạng bài chính và lưu ý khi làm bài kiểm tra.",
    },
    "experience": {
        "opening": "Nêu rõ nhiệm vụ, mục tiêu và dụng cụ hoặc phần mềm theo tài liệu.",
        "knowledge": "Tách quy trình đo đạc, vẽ hình hoặc tính toán thành các bước ngắn, dễ làm.",
        "practice": "Hướng dẫn thực hành đo, tính và ghi số liệu theo mẫu nếu tài liệu có.",
        "application": "Nêu yêu cầu báo cáo kết quả và tiêu chí nhận xét sản phẩm.",
    },
}

# --- Tách ký hiệu trong công thức LaTeX ---------------------------------------------------------

# Các lệnh chứa chữ bình thường hoặc tập số, không phải biến cần giải nghĩa.
_TEXT_COMMANDS = (
    "text",
    "textrm",
    "textit",
    "textbf",
    "mbox",
    "hbox",
    "operatorname",
    "mathbb",
    "begin",
    "end",
)

# Chữ Hi Lạp dùng làm ký hiệu (bỏ \pi vì là hằng số π).
_GREEK_VARIANTS: dict[str, str] = {
    "varepsilon": "epsilon",
    "varphi": "phi",
    "vartheta": "theta",
    "varrho": "rho",
    "varsigma": "sigma",
}

_GREEK_COMMANDS = frozenset(
    {
        "alpha",
        "beta",
        "gamma",
        "delta",
        "epsilon",
        "zeta",
        "eta",
        "theta",
        "iota",
        "kappa",
        "lambda",
        "mu",
        "nu",
        "xi",
        "rho",
        "sigma",
        "tau",
        "upsilon",
        "phi",
        "chi",
        "psi",
        "omega",
        "Gamma",
        "Delta",
        "Theta",
        "Lambda",
        "Xi",
        "Pi",
        "Sigma",
        "Upsilon",
        "Phi",
        "Psi",
        "Omega",
        *_GREEK_VARIANTS,
    }
)

_UNICODE_GREEK: dict[str, str] = {
    "α": "\\alpha",
    "β": "\\beta",
    "γ": "\\gamma",
    "δ": "\\delta",
    "ε": "\\epsilon",
    "ζ": "\\zeta",
    "η": "\\eta",
    "θ": "\\theta",
    "ι": "\\iota",
    "κ": "\\kappa",
    "λ": "\\lambda",
    "μ": "\\mu",
    "ν": "\\nu",
    "ξ": "\\xi",
    "ρ": "\\rho",
    "σ": "\\sigma",
    "τ": "\\tau",
    "υ": "\\upsilon",
    "φ": "\\phi",
    "ϕ": "\\phi",
    "χ": "\\chi",
    "ψ": "\\psi",
    "ω": "\\omega",
    "Γ": "\\Gamma",
    "Δ": "\\Delta",
    "Θ": "\\Theta",
    "Λ": "\\Lambda",
    "Ξ": "\\Xi",
    "Π": "\\Pi",
    "Σ": "\\Sigma",
    "Υ": "\\Upsilon",
    "Φ": "\\Phi",
    "Ψ": "\\Psi",
    "Ω": "\\Omega",
}

_MATH_FUNCTIONS = frozenset(
    {
        "sin",
        "cos",
        "tan",
        "cot",
        "tg",
        "cotg",
        "sec",
        "csc",
        "arcsin",
        "arccos",
        "arctan",
        "sinh",
        "cosh",
        "tanh",
        "log",
        "ln",
        "lg",
        "exp",
        "lim",
        "max",
        "min",
        "mod",
        "det",
        "deg",
        "gcd",
        "lcm",
        "sgn",
        "const",
    }
)

# Hằng số toán học phổ biến khi đứng riêng hoặc làm cơ số mũ (e^x).
_EULER_POWER = re.compile(r"(?<![A-Za-z])e(?=\s*\^)")
_SUBSCRIPT_SIMPLE = re.compile(r"_(?:\\[A-Za-z]+|[A-Za-z0-9])")
_LATEX_COMMAND = re.compile(r"\\([A-Za-z]+)")
_ESCAPED_PUNCT = re.compile(r"\\[^A-Za-z]")
_TOKEN_RE = re.compile(r"\\([A-Za-z]+)|([A-Za-z]+)|([α-ωΑ-Ωϕ])")
_SEGMENT_RE = re.compile(r"^[A-Z]{2,3}$")


def _read_braced(text: str, start: int) -> tuple[str, int] | None:
    """Đọc nhóm `{...}` cân bằng bắt đầu tại `start` (sau khi bỏ khoảng trắng)."""
    i = start
    n = len(text)
    while i < n and text[i].isspace():
        i += 1
    if i >= n or text[i] != "{":
        return None
    depth = 0
    escaped = False
    for j in range(i, n):
        ch = text[j]
        if escaped:
            # Dấu ngoặc trong \{ và \} là ký tự, không mở hay đóng nhóm.
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1 : j], j + 1
    return None


def _strip_command_with_brace(text: str, command: str) -> str:
    """Xóa `\\command{...}` kể cả khi có ngoặc nhọn lồng nhau."""
    needle = f"\\{command}"
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        pos = text.find(needle, i)
        if pos == -1:
            out.append(text[i:])
            break
        end_cmd = pos + len(needle)
        # Không cắt nhầm tiền tố của lệnh dài hơn (ví dụ \text trong \textbf).
        if end_cmd < n and text[end_cmd].isalpha():
            out.append(text[i:end_cmd])
            i = end_cmd
            continue
        braced = _read_braced(text, end_cmd)
        if braced is None:
            out.append(text[i:end_cmd])
            i = end_cmd
            continue
        out.append(text[i:pos])
        out.append(" ")
        i = braced[1]
    return "".join(out)


def _strip_subscripts(text: str) -> str:
    """Bỏ chỉ số dưới `_{...}` và `_x` để giữ phần ký hiệu chính."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "_":
            braced = _read_braced(text, i + 1)
            if braced is not None:
                i = braced[1]
                continue
        out.append(text[i])
        i += 1
    return _SUBSCRIPT_SIMPLE.sub("", "".join(out))


def _canonical_greek(name: str) -> str:
    return f"\\{_GREEK_VARIANTS.get(name, name)}"


def extract_formula_symbols(latex: str) -> list[str]:
    """Tách các ký hiệu biến trong công thức LaTeX, giữ thứ tự xuất hiện, không trùng."""
    cleaned = latex
    for cmd in _TEXT_COMMANDS:
        cleaned = _strip_command_with_brace(cleaned, cmd)
    cleaned = _strip_subscripts(cleaned)
    cleaned = _EULER_POWER.sub(" ", cleaned)
    cleaned = _ESCAPED_PUNCT.sub(" ", cleaned)

    symbols: list[str] = []
    seen: set[str] = set()

    def add(sym: str) -> None:
        if sym not in seen:
            seen.add(sym)
            symbols.append(sym)

    for match in _TOKEN_RE.finditer(cleaned):
        cmd, word, unicode_greek = match.groups()
        if cmd:
            if cmd in _GREEK_COMMANDS:
                add(_canonical_greek(cmd))
        elif unicode_greek:
            if unicode_greek in _UNICODE_GREEK:
                add(_UNICODE_GREEK[unicode_greek])
        elif word:
            if word.lower() in _MATH_FUNCTIONS:
                continue
            if _SEGMENT_RE.match(word):
                add(word)
            else:
                for ch in word:
                    add(ch)
    return symbols


def extract_legend_symbols(items: Sequence[FormulaSymbol]) -> set[str]:
    """Tách các ký hiệu đã được giải nghĩa trong danh sách `formula_legend.items`."""
    explained: set[str] = set()
    for item in items:
        raw = item.symbol.strip()
        # Bỏ phần chú thích trong ngoặc đơn sau ký hiệu, ví dụ "$t$ (t > 0)" hoặc "a, b (a ≠ 0)".
        raw = re.sub(r"\s*\([^)]*\)", "", raw)
        raw = raw.replace("$", "")
        for part in re.split(r"[,;]|\bvà\b", raw):
            explained.update(extract_formula_symbols(part))
    return explained


# --- Kiểm tra điều kiện xác định của công thức chính --------------------------------------------

_FRAC_RE = re.compile(r"\\(?:d|t)?frac(?![A-Za-z])")
_SQRT_RE = re.compile(r"\\sqrt(?![A-Za-z])")
_LOG_RE = re.compile(r"(?:\\(?:log|ln|lg)|(?<![A-Za-z\\])(?:log|ln|lg))(?![A-Za-z])")

_CONDITION_WORDS = (
    "điều kiện",
    "đkxđ",
    "đk:",
    "tập xác định",
    "miền xác định",
    "xác định khi",
)
_CONDITION_SIGNS = re.compile(
    r"[≠≥≤]|\\(?:neq|ne|geq|ge|leq|le|gt|lt)(?![A-Za-z])|(?<![-=])>|<(?!-)"
)


def _read_latex_arg(text: str, start: int) -> tuple[str, int] | None:
    """Đọc một đối số LaTeX: `{...}`, hoặc một lệnh `\\cmd`, hoặc một ký tự đơn."""
    braced = _read_braced(text, start)
    if braced is not None:
        return braced
    i = start
    n = len(text)
    while i < n and text[i].isspace():
        i += 1
    if i >= n:
        return None
    if text[i] == "\\":
        m = _LATEX_COMMAND.match(text, i)
        if m:
            return m.group(0), m.end()
    return text[i], i + 1


def _read_log_arg(text: str, start: int) -> tuple[str, int]:
    """Đọc phần đối số sau `\\log` (bỏ qua cơ số `_...` nếu có, nhưng kiểm tra cả cơ số)."""
    i = start
    n = len(text)
    parts: list[str] = []
    # Cơ số logarit dạng _2 hoặc _{a}
    while i < n and text[i].isspace():
        i += 1
    if i < n and text[i] == "_":
        base = _read_latex_arg(text, i + 1)
        if base is not None:
            parts.append(base[0])
            i = base[1]
    while i < n and text[i].isspace():
        i += 1
    # Bỏ qua \left nếu có
    if text.startswith("\\left", i):
        i += 5
        while i < n and text[i].isspace():
            i += 1
    if i < n and text[i] == "(":
        depth = 0
        for j in range(i, n):
            if text[j] == "(":
                depth += 1
            elif text[j] == ")":
                depth -= 1
                if depth == 0:
                    parts.append(text[i + 1 : j])
                    return " ".join(parts), j + 1
        parts.append(text[i + 1 :])
        return " ".join(parts), n
    arg = _read_latex_arg(text, i)
    if arg is not None:
        parts.append(arg[0])
        return " ".join(parts), arg[1]
    return " ".join(parts), i


def _is_even_root(index_text: str | None) -> bool:
    """Không ghi bậc là căn bậc 2 (chẵn). Có bậc lẻ như 3, 5 thì không cần điều kiện."""
    if not index_text:
        return True
    cleaned = index_text.strip()
    if cleaned.isdigit():
        return int(cleaned) % 2 == 0
    return cleaned.startswith("2")


def formula_needs_condition(latex: str) -> list[str]:
    """Trả danh sách lý do công thức cần điều kiện xác định (rỗng nếu không cần)."""
    reasons: list[str] = []

    for match in _FRAC_RE.finditer(latex):
        num = _read_latex_arg(latex, match.end())
        if num is None:
            continue
        den = _read_latex_arg(latex, num[1])
        if den is not None and extract_formula_symbols(den[0]):
            reasons.append("biến ở mẫu số")
            break

    for match in _SQRT_RE.finditer(latex):
        pos = match.end()
        while pos < len(latex) and latex[pos].isspace():
            pos += 1
        root_index: str | None = None
        if pos < len(latex) and latex[pos] == "[":
            end_bracket = latex.find("]", pos + 1)
            if end_bracket != -1:
                root_index = latex[pos + 1 : end_bracket]
                pos = end_bracket + 1
        if not _is_even_root(root_index):
            continue
        radicand = _read_latex_arg(latex, pos)
        if radicand is not None and extract_formula_symbols(radicand[0]):
            reasons.append("biến trong căn bậc chẵn")
            break

    for match in _LOG_RE.finditer(latex):
        arg_text, _ = _read_log_arg(latex, match.end())
        if extract_formula_symbols(arg_text):
            reasons.append("biến trong logarit")
            break

    return reasons


def text_mentions_condition(text: str) -> bool:
    """Đoạn chữ của cả phần đã có nhắc tới điều kiện hoặc tập xác định chưa."""
    normalized = unicodedata.normalize("NFC", text).casefold()
    if any(word in normalized for word in _CONDITION_WORDS):
        return True
    return _CONDITION_SIGNS.search(text) is not None


class MathHooks(SubjectHooks):
    """Lệnh thêm cho AI và kiểm tra công thức cho môn Toán."""

    def before_outline(self, ctx: PackContext, document_map: str) -> PromptAddition:
        lesson_type = ctx.lesson_type_id or "new_lesson"
        lines = [_OUTLINE_RULES.get(lesson_type, _OUTLINE_RULES["new_lesson"])]
        if lesson_type in _OPTION_LESSON_TYPES:
            exercises = ctx.options.get("exercises")
            if isinstance(exercises, int) and not isinstance(exercises, bool):
                if exercises == 0:
                    lines.append("Không đưa bài tập tự luyện vào dàn ý.")
                else:
                    lines.append(
                        f"Dự trù khoảng {exercises} bài tập lấy từ tài liệu "
                        "(nếu tài liệu có ít hơn thì lấy hết số sẵn có)."
                    )
        return PromptAddition(text="\n".join(lines))

    def chapter_prompt(
        self, ctx: PackContext, chapter: Chapter, source: SourceText
    ) -> PromptAddition:
        lesson_type = ctx.lesson_type_id or "new_lesson"
        role_rules = _CHAPTER_RULES.get(lesson_type, _CHAPTER_RULES["new_lesson"])
        lines: list[str] = []
        if role_rule := role_rules.get(chapter.activity):
            lines.append(role_rule)

        if lesson_type in _OPTION_LESSON_TYPES:
            if chapter.activity in ("knowledge", "practice"):
                worked = ctx.options.get("worked_solution", "steps")
                if worked == "hint":
                    lines.append(
                        "Với lời giải mẫu, chỉ nêu hướng giải và các ý chính để học sinh tự tính."
                    )
                else:
                    lines.append(
                        "Với lời giải mẫu, dùng khối step_derivation trình bày từng bước biến đổi."
                    )

            pitfalls = ctx.options.get("pitfalls", True)
            if pitfalls is not False and chapter.activity in ("practice", "application"):
                lines.append(
                    "Nếu tài liệu hoặc dạng bài có chỗ dễ nhầm dấu, điều kiện hay biến đổi, "
                    "nhắc bằng khối pitfall_alert."
                )

            exercises = ctx.options.get("exercises")
            if chapter.activity == "practice" and isinstance(exercises, int) and not isinstance(
                exercises, bool
            ):
                if exercises == 0:
                    lines.append("Không đưa bài tập tự luyện trong phần này.")
                else:
                    lines.append(
                        f"Bố trí tổng khoảng {exercises} bài tập lấy từ tài liệu "
                        "(không tự bịa thêm nếu tài liệu ít hơn)."
                    )

        return PromptAddition(text="\n".join(lines))

    def after_chapter(
        self,
        ctx: PackContext,
        chapter: Chapter,
        slides: Sequence[SlideSpec],
        source: SourceText,
    ) -> list[Issue]:
        issues: list[Issue] = []
        chapter_text = "\n".join(visible_text(slide) for slide in slides)
        has_condition = text_mentions_condition(chapter_text)

        for idx, slide in enumerate(slides):
            for element in visible_elements(slide):
                if not isinstance(element, FormulaLegendElement):
                    continue
                formula_syms = extract_formula_symbols(element.formula_latex)
                explained = extract_legend_symbols(element.items)
                missing = [
                    sym
                    for sym in formula_syms
                    if sym not in explained
                    and not (_SEGMENT_RE.match(sym) and all(ch in explained for ch in sym))
                ]
                if missing:
                    issues.append(
                        Issue(
                            message=(
                                "Bảng giải nghĩa công thức chưa giải thích ký hiệu: "
                                f"{', '.join(missing)}."
                            ),
                            index=idx,
                        )
                    )

            if slide.formula_latex and not has_condition:
                reasons = formula_needs_condition(slide.formula_latex)
                if reasons:
                    issues.append(
                        Issue(
                            message=(
                                f"Công thức có {', '.join(reasons)} "
                                "nhưng phần này chưa nêu điều kiện xác định."
                            ),
                            index=idx,
                        )
                    )

        return issues
