"""Đổi khối chuyên môn của slide thành dàn nội dung chung cho HTML, PNG và PowerPoint."""

import logging
from dataclasses import dataclass
from typing import Any, Literal

from app.media.slide_spec import (
    CauseEffectMatrixElement,
    CodeSpotlightElement,
    ComplexityChipsElement,
    DialogueBubblesElement,
    ElementPart,
    ErrorCorrectionPairElement,
    FlowDiagramElement,
    FormulaLegendElement,
    GrammarPatternElement,
    IoTraceElement,
    KeyTakeawaysElement,
    MiniQuizElement,
    ObjectiveListElement,
    PitfallAlertElement,
    SlideElement,
    SlideSpec,
    SourceQuoteElement,
    StatCardsElement,
    StepDerivationElement,
    TheoremBoxElement,
    TimelineStripElement,
    UnknownElement,
    VocabCardElement,
)

logger = logging.getLogger(__name__)

LineKind = Literal["text", "formula", "code"]


@dataclass(frozen=True)
class InlineSegment:
    """Một đoạn chữ thường hoặc LaTeX trong cùng một câu."""

    text: str
    math: bool = False


@dataclass(frozen=True)
class OutlineLine:
    """Một dòng nội dung của khối, tách biệt khỏi cách vẽ của từng định dạng."""

    text: str
    kind: LineKind = "text"
    label: str = ""
    inline_math: bool = False


@dataclass(frozen=True)
class ElementOutline:
    """Dàn chung của một khối chuyên môn."""

    kind: str
    title: str
    lines: tuple[OutlineLine, ...]
    answer: tuple[OutlineLine, ...] = ()


_THEOREM_KIND_LABELS: dict[str, str] = {
    "theorem": "Định lý",
    "definition": "Định nghĩa",
    "corollary": "Hệ quả",
    "law": "Định luật",
    "lemma": "Bổ đề",
}

_GREEK_AND_SYMBOLS: dict[str, str] = {
    "alpha": "α",
    "beta": "β",
    "gamma": "γ",
    "delta": "δ",
    "epsilon": "ε",
    "varepsilon": "ε",
    "zeta": "ζ",
    "eta": "η",
    "theta": "θ",
    "vartheta": "θ",
    "iota": "ι",
    "kappa": "κ",
    "lambda": "λ",
    "mu": "μ",
    "nu": "ν",
    "xi": "ξ",
    "pi": "π",
    "varpi": "π",
    "rho": "ρ",
    "varrho": "ρ",
    "sigma": "σ",
    "varsigma": "ς",
    "tau": "τ",
    "upsilon": "υ",
    "phi": "φ",
    "varphi": "φ",
    "chi": "χ",
    "psi": "ψ",
    "omega": "ω",
    "Gamma": "Γ",
    "Delta": "Δ",
    "Theta": "Θ",
    "Lambda": "Λ",
    "Xi": "Ξ",
    "Pi": "Π",
    "Sigma": "Σ",
    "Upsilon": "Υ",
    "Phi": "Φ",
    "Psi": "Ψ",
    "Omega": "Ω",
    "cdot": "·",
    "times": "×",
    "div": "÷",
    "pm": "±",
    "mp": "∓",
    "le": "≤",
    "leq": "≤",
    "ge": "≥",
    "geq": "≥",
    "ne": "≠",
    "neq": "≠",
    "approx": "≈",
    "equiv": "≡",
    "sim": "∼",
    "simeq": "≃",
    "propto": "∝",
    "infty": "∞",
    "to": "→",
    "rightarrow": "→",
    "leftarrow": "←",
    "leftrightarrow": "↔",
    "Rightarrow": "⇒",
    "Leftarrow": "⇐",
    "Leftrightarrow": "⇔",
    "iff": "⇔",
    "in": "∈",
    "notin": "∉",
    "subset": "⊂",
    "subseteq": "⊆",
    "supset": "⊃",
    "supseteq": "⊇",
    "cup": "∪",
    "cap": "∩",
    "emptyset": "∅",
    "forall": "∀",
    "exists": "∃",
    "partial": "∂",
    "nabla": "∇",
    "sum": "∑",
    "prod": "∏",
    "int": "∫",
    "circ": "°",
    "deg": "°",
    "dots": "…",
    "ldots": "…",
    "cdots": "⋯",
    "angle": "∠",
    "perp": "⊥",
    "parallel": "∥",
    "triangle": "△",
    "quad": " ",
    "qquad": " ",
    "mid": " | ",
    "nmid": "∤",
    "vdots": "⋮",
    "setminus": "∖",
    "nsubseteq": "⊈",
    "nsubset": "⊄",
    "subsetneq": "⊊",
    "supsetneq": "⊋",
    "complement": "∁",
    "land": "∧",
    "wedge": "∧",
    "lor": "∨",
    "vee": "∨",
    "lnot": "¬",
    "neg": "¬",
    "implies": "⇒",
    "impliedby": "⇐",
    "mapsto": "↦",
    "cong": "≅",
    "varnothing": "∅",
    "nexists": "∄",
    "ell": "ℓ",
    "prime": "′",
    "lt": "<",
    "gt": ">",
    "colon": ":",
    "bigcup": "⋃",
    "bigcap": "⋂",
    "therefore": "∴",
    "because": "∵",
    "hbar": "ℏ",
    "uparrow": "↑",
    "downarrow": "↓",
    "rightleftharpoons": "⇌",
    "longrightarrow": "→",
    "star": "⋆",
    "bullet": "•",
    "lbrace": "{",
    "rbrace": "}",
    "langle": "⟨",
    "rangle": "⟩",
    "lvert": "|",
    "rvert": "|",
    "vert": "|",
    "lVert": "‖",
    "rVert": "‖",
    "Vert": "‖",
    "lfloor": "⌊",
    "rfloor": "⌋",
    "lceil": "⌈",
    "rceil": "⌉",
    "limits": "",
    "displaystyle": "",
    "left": "",
    "right": "",
}

_UNWRAP_COMMANDS = frozenset(
    {
        "text",
        "textrm",
        "textbf",
        "textit",
        "mathrm",
        "mathbf",
        "mathit",
        "mathsf",
        "mathcal",
        "operatorname",
        "vec",
        "overrightarrow",
        "widehat",
        "hat",
        "bar",
        "tilde",
        "dot",
        "ddot",
        "overline",
        "underline",
        "boxed",
    }
)

_NUMBER_SETS: dict[str, str] = {"N": "ℕ", "Z": "ℤ", "Q": "ℚ", "R": "ℝ", "C": "ℂ", "P": "ℙ"}

# `\not` đứng trước một ký hiệu, ví dụ `\not\subset`.
_NEGATED: dict[str, str] = {
    "∈": "∉",
    "⊂": "⊄",
    "⊆": "⊈",
    "⊃": "⊅",
    "⊇": "⊉",
    "=": "≠",
    "≡": "≢",
    "∃": "∄",
    "∥": "∦",
    "|": "∤",
}

_SUPERSCRIPTS: dict[str, str] = {
    "0": "⁰",
    "1": "¹",
    "2": "²",
    "3": "³",
    "4": "⁴",
    "5": "⁵",
    "6": "⁶",
    "7": "⁷",
    "8": "⁸",
    "9": "⁹",
    "+": "⁺",
    "-": "⁻",
    "=": "⁼",
    "(": "⁽",
    ")": "⁾",
    "n": "ⁿ",
    "i": "ⁱ",
}

_SUBSCRIPTS: dict[str, str] = {
    "0": "₀",
    "1": "₁",
    "2": "₂",
    "3": "₃",
    "4": "₄",
    "5": "₅",
    "6": "₆",
    "7": "₇",
    "8": "₈",
    "9": "₉",
    "+": "₊",
    "-": "₋",
    "=": "₌",
    "(": "₍",
    ")": "₎",
    "a": "ₐ",
    "e": "ₑ",
    "h": "ₕ",
    "i": "ᵢ",
    "j": "ⱼ",
    "k": "ₖ",
    "l": "ₗ",
    "m": "ₘ",
    "n": "ₙ",
    "o": "ₒ",
    "p": "ₚ",
    "r": "ᵣ",
    "s": "ₛ",
    "t": "ₜ",
    "u": "ᵤ",
    "v": "ᵥ",
    "x": "ₓ",
}


def split_inline_math(text: str) -> list[InlineSegment]:
    """Tách câu chữ có công thức `$...$` giống hệt `inline-math.ts` của bản web."""
    if not text:
        return []

    segments: list[InlineSegment] = []
    plain: list[str] = []

    def flush_plain() -> None:
        if plain:
            segments.append(InlineSegment("".join(plain), math=False))
            plain.clear()

    i = 0
    n = len(text)
    while i < n:
        if text[i] == "\\" and i + 1 < n and text[i + 1] == "$":
            plain.append("$")
            i += 2
            continue

        if text[i] == "$":
            # Cặp rỗng $$ giữ nguyên là chữ thường.
            if i + 1 < n and text[i + 1] == "$":
                plain.append("$$")
                i += 2
                continue

            # Dấu $ mở không được ở cuối chuỗi hoặc đứng trước khoảng trắng.
            if i + 1 < n and not text[i + 1].isspace():
                close = -1
                j = i + 1
                while j < n:
                    if text[j] == "\\" and j + 1 < n and text[j + 1] in ("$", "\\"):
                        j += 2
                        continue
                    if text[j] == "$":
                        valid_close = (
                            j > i + 1
                            and not text[j - 1].isspace()
                            and not (j + 1 < n and text[j + 1].isdigit())
                        )
                        if valid_close:
                            close = j
                        break
                    j += 1

                if close > i + 1:
                    flush_plain()
                    segments.append(InlineSegment(text[i + 1 : close], math=True))
                    i = close + 1
                    continue

        plain.append(text[i])
        i += 1

    flush_plain()
    return segments


def _read_arg(text: str, pos: int) -> tuple[str, int]:
    """Đọc một tham số LaTeX (`{...}` hoặc một ký tự/lệnh đơn) từ vị trí `pos`."""
    n = len(text)
    while pos < n and text[pos].isspace():
        pos += 1
    if pos >= n:
        return "", pos
    if text[pos] == "{":
        depth = 1
        start = pos + 1
        pos += 1
        while pos < n and depth > 0:
            if text[pos] == "\\" and pos + 1 < n:
                pos += 2
                continue
            if text[pos] == "{":
                depth += 1
            elif text[pos] == "}":
                depth -= 1
            pos += 1
        end = pos - 1 if depth == 0 else pos
        return text[start:end], pos
    if text[pos] == "\\" and pos + 1 < n:
        end = pos + 1
        if text[end].isalpha():
            while end < n and text[end].isalpha():
                end += 1
        else:
            end += 1
        return text[pos:end], end
    return text[pos], pos + 1


def _needs_parens(expr: str) -> bool:
    return any(op in expr[1:] for op in ("+", "-", " "))


def _convert_latex(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\":
            if i + 1 >= n:
                i += 1
                continue
            nxt = text[i + 1]
            if nxt in (",", "!"):
                i += 2
                continue
            if nxt in (";", ":", " "):
                out.append(" ")
                i += 2
                continue
            if nxt == "\\":
                out.append(" ")
                i += 2
                continue
            if not nxt.isalpha():
                out.append(nxt)
                i += 2
                continue

            end = i + 1
            while end < n and text[end].isalpha():
                end += 1
            cmd = text[i + 1 : end]
            i = end

            if cmd in ("frac", "dfrac", "tfrac"):
                num, i = _read_arg(text, i)
                den, i = _read_arg(text, i)
                num_s = _convert_latex(num).strip()
                den_s = _convert_latex(den).strip()
                if _needs_parens(num_s):
                    num_s = f"({num_s})"
                if _needs_parens(den_s):
                    den_s = f"({den_s})"
                out.append(f"{num_s}/{den_s}")
            elif cmd == "sqrt":
                # Bỏ qua bậc căn tùy chọn [n] nếu có, giữ đơn giản.
                if i < n and text[i] == "[":
                    close_b = text.find("]", i + 1)
                    if close_b != -1:
                        i = close_b + 1
                arg, i = _read_arg(text, i)
                arg_s = _convert_latex(arg).strip()
                out.append(f"√({arg_s})" if len(arg_s) > 1 and _needs_parens(arg_s) else f"√{arg_s}")
            elif cmd == "mathbb":
                arg, i = _read_arg(text, i)
                out.append("".join(_NUMBER_SETS.get(c, c) for c in _convert_latex(arg)))
            elif cmd == "not":
                arg, i = _read_arg(text, i)
                symbol = _convert_latex(arg).strip()
                out.append(_NEGATED.get(symbol, f"{symbol}\u0338"))
            elif cmd in _UNWRAP_COMMANDS:
                arg, i = _read_arg(text, i)
                out.append(_convert_latex(arg))
            elif cmd in _GREEK_AND_SYMBOLS:
                out.append(_GREEK_AND_SYMBOLS[cmd])
            else:
                # Lệnh lạ thì bỏ dấu gạch chéo, giữ tên lệnh.
                out.append(cmd)
        elif ch in ("^", "_"):
            arg, i = _read_arg(text, i + 1)
            converted = _convert_latex(arg).strip()
            table = _SUPERSCRIPTS if ch == "^" else _SUBSCRIPTS
            if converted and all(c in table for c in converted):
                out.append("".join(table[c] for c in converted))
            elif converted:
                out.append(f"{ch}({converted})" if len(converted) > 1 else f"{ch}{converted}")
        elif ch in ("{", "}"):
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def plain_math(latex: str) -> str:
    """Đổi công thức LaTeX ngắn thành chữ đọc được cho PowerPoint và PNG; không ném lỗi."""
    try:
        cleaned = latex.strip()
        if not cleaned:
            return ""
        result = _convert_latex(cleaned)
        return " ".join(result.split())
    except Exception:
        return latex


def plain_inline_math(text: str, *, enabled: bool = True) -> str:
    """Đổi các đoạn `$...$` trong câu thành chữ thường khi khối hỗ trợ công thức trong câu."""
    if not enabled or not text:
        return text
    return "".join(
        plain_math(seg.text) if seg.math else seg.text for seg in split_inline_math(text)
    )


def plain_slide_math(slide: SlideSpec) -> SlideSpec:
    """Bản sao của slide với công thức `$...$` trong tiêu đề, ý, cột, dòng ghi nhớ đã thành chữ thường."""
    changes: dict[str, Any] = {}
    for name in ("title", "subtitle", "bullets", "left_column", "right_column", "callout"):
        value = getattr(slide, name)
        if isinstance(value, list):
            changes[name] = [plain_inline_math(item) for item in value]
        elif value:
            changes[name] = plain_inline_math(value)
    return slide.model_copy(update=changes)


def _collect_strings(value: Any, out: list[str]) -> None:
    """Gom mọi chuỗi khác rỗng trong dữ liệu JSON theo thứ tự xuất hiện."""
    if isinstance(value, str):
        text = value.strip()
        if text:
            out.append(text)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect_strings(item, out)
    elif isinstance(value, dict):
        for item in value.values():
            _collect_strings(item, out)


def _fallback_outline(element: Any, kind: str) -> ElementOutline:
    """Dàn chữ dự phòng cho UnknownElement hoặc khi hàm outline của gói bị lỗi."""
    raw = element.model_dump(mode="json") if isinstance(element, ElementPart) else {}
    body = {key: value for key, value in raw.items() if key != "type"} if isinstance(raw, dict) else {}
    texts: list[str] = []
    _collect_strings(body, texts)
    return ElementOutline(kind=kind, title="", lines=tuple(OutlineLine(text) for text in texts))


def outline_element(element: SlideElement) -> ElementOutline:
    """Đổi một khối chuyên môn (19 loại sẵn có, khối của gói hoặc UnknownElement) thành dàn chung."""
    if isinstance(element, TheoremBoxElement):
        prefix = element.label or _THEOREM_KIND_LABELS[element.kind]
        lines: list[OutlineLine] = []
        if element.hypothesis:
            lines.append(OutlineLine(element.hypothesis, label="Giả thiết", inline_math=True))
        lines.append(OutlineLine(element.conclusion, label="Kết luận", inline_math=True))
        if element.formula_latex:
            lines.append(OutlineLine(element.formula_latex, kind="formula"))
        return ElementOutline(
            kind=element.type,
            title=f"{prefix}: {element.title}",
            lines=tuple(lines),
        )

    if isinstance(element, FormulaLegendElement):
        lines = [OutlineLine(element.formula_latex, kind="formula")]
        for item in element.items:
            meaning = f"{item.meaning} ({item.unit})" if item.unit else item.meaning
            lines.append(OutlineLine(meaning, label=item.symbol, inline_math=True))
        return ElementOutline(
            kind=element.type,
            title=element.caption or "",
            lines=tuple(lines),
        )

    if isinstance(element, StepDerivationElement):
        lines = []
        for idx, step in enumerate(element.steps, start=1):
            step_label = step.label or f"Bước {idx}"
            if step.is_latex:
                lines.append(OutlineLine(step.expression, kind="formula", label=step_label))
                if step.note:
                    lines.append(OutlineLine(step.note, inline_math=True))
            else:
                text = f"{step.expression} — {step.note}" if step.note else step.expression
                lines.append(OutlineLine(text, label=step_label, inline_math=True))
        return ElementOutline(
            kind=element.type,
            title=element.title or "",
            lines=tuple(lines),
        )

    if isinstance(element, PitfallAlertElement):
        return ElementOutline(
            kind=element.type,
            title=element.title,
            lines=(
                OutlineLine(element.mistake, label="Lỗi thường gặp", inline_math=True),
                OutlineLine(element.fix, label="Cách sửa", inline_math=True),
            ),
        )

    if isinstance(element, CodeSpotlightElement):
        if element.filename and element.language:
            title = f"{element.filename} ({element.language})"
        else:
            title = element.filename or element.language
        # Ngôn ngữ đã nằm ở tiêu đề khối, không lặp lại ở nhãn đoạn code.
        lines = [OutlineLine(element.code, kind="code")]
        if element.caption:
            lines.append(OutlineLine(element.caption))
        return ElementOutline(kind=element.type, title=title, lines=tuple(lines))

    if isinstance(element, IoTraceElement):
        lines = []
        if element.input or element.input_label:
            lines.append(
                OutlineLine(element.input, kind="code", label=element.input_label or "Đầu vào")
            )
        if element.output or element.output_label:
            lines.append(
                OutlineLine(element.output, kind="code", label=element.output_label or "Đầu ra")
            )
        if element.note:
            lines.append(OutlineLine(element.note))
        return ElementOutline(kind=element.type, title=element.title or "", lines=tuple(lines))

    if isinstance(element, FlowDiagramElement):
        node_labels = {node.id: node.label for node in element.nodes}
        lines = []
        for node in element.nodes:
            text = f"{node.label} — {node.sublabel}" if node.sublabel else node.label
            lines.append(OutlineLine(text))
        for edge in element.edges:
            src = node_labels.get(edge.source, edge.source)
            dst = node_labels.get(edge.to, edge.to)
            text = f"{src} → {dst} ({edge.label})" if edge.label else f"{src} → {dst}"
            lines.append(OutlineLine(text))
        return ElementOutline(kind=element.type, title=element.title or "", lines=tuple(lines))

    if isinstance(element, ComplexityChipsElement):
        lines = [
            OutlineLine(element.time_complexity, label="Thời gian"),
            OutlineLine(element.space_complexity, label="Bộ nhớ"),
        ]
        lines.extend(OutlineLine(item, label="Ưu điểm") for item in element.pros)
        lines.extend(OutlineLine(item, label="Đánh đổi") for item in element.tradeoffs)
        return ElementOutline(kind=element.type, title="", lines=tuple(lines))

    if isinstance(element, StatCardsElement):
        lines = []
        for item in element.items:
            text = f"{item.label} — {item.detail}" if item.detail else item.label
            lines.append(OutlineLine(text, label=item.value))
        return ElementOutline(kind=element.type, title="", lines=tuple(lines))

    if isinstance(element, TimelineStripElement):
        lines = []
        for milestone in element.milestones:
            text = (
                f"{milestone.title} — {milestone.description}"
                if milestone.description
                else milestone.title
            )
            lines.append(OutlineLine(text, label=milestone.period))
        return ElementOutline(kind=element.type, title=element.title or "", lines=tuple(lines))

    if isinstance(element, CauseEffectMatrixElement):
        sep = " ↔ " if element.mode == "contrast" else " → "
        lines = [OutlineLine(f"{row.left}{sep}{row.right}") for row in element.rows]
        return ElementOutline(
            kind=element.type,
            title=f"{element.left_title}{sep}{element.right_title}",
            lines=tuple(lines),
        )

    if isinstance(element, SourceQuoteElement):
        lines = [OutlineLine(f"“{element.quote}”")]
        if element.attribution:
            lines.append(OutlineLine(element.attribution, label="Nguồn"))
        return ElementOutline(kind=element.type, title="", lines=tuple(lines))

    if isinstance(element, VocabCardElement):
        lines = []
        for item in element.items:
            head = [item.term]
            if item.part_of_speech:
                head.append(f"({item.part_of_speech})")
            if item.ipa:
                head.append(item.ipa)
            body = f"{item.meaning} — {item.example}" if item.example else item.meaning
            lines.append(OutlineLine(body, label=" ".join(head)))
        return ElementOutline(kind=element.type, title="", lines=tuple(lines))

    if isinstance(element, GrammarPatternElement):
        slots = " + ".join(
            f"{slot.text} ({slot.role})" if slot.role else slot.text for slot in element.slots
        )
        lines = [OutlineLine(slots)]
        if element.example:
            lines.append(OutlineLine(element.example, label="Ví dụ"))
        if element.note:
            lines.append(OutlineLine(element.note, label="Lưu ý"))
        return ElementOutline(kind=element.type, title=element.title or "", lines=tuple(lines))

    if isinstance(element, DialogueBubblesElement):
        lines = [
            OutlineLine(
                f"{turn.text} ({turn.translation})" if turn.translation else turn.text,
                label=turn.speaker,
            )
            for turn in element.turns
        ]
        return ElementOutline(kind=element.type, title=element.context or "", lines=tuple(lines))

    if isinstance(element, ErrorCorrectionPairElement):
        lines = []
        for pair in element.pairs:
            text = f"✗ {pair.incorrect} → ✓ {pair.correct}"
            if pair.explanation:
                text = f"{text} ({pair.explanation})"
            lines.append(OutlineLine(text))
        return ElementOutline(kind=element.type, title=element.title or "", lines=tuple(lines))

    if isinstance(element, ObjectiveListElement):
        return ElementOutline(
            kind=element.type,
            title=element.title or "Mục tiêu bài học",
            lines=tuple(OutlineLine(item.text, inline_math=True) for item in element.items),
        )

    if isinstance(element, KeyTakeawaysElement):
        return ElementOutline(
            kind=element.type,
            title=element.title or "Ghi nhớ",
            lines=tuple(OutlineLine(item, inline_math=True) for item in element.items),
        )

    if isinstance(element, MiniQuizElement):
        lines = [OutlineLine(element.question, inline_math=True)]
        for idx, option in enumerate(element.options):
            lines.append(OutlineLine(option, label=chr(65 + idx), inline_math=True))
        answer_letter = chr(65 + element.correct_index)
        answer: list[OutlineLine] = [OutlineLine(f"Đáp án: {answer_letter}")]
        if element.explanation:
            answer.append(OutlineLine(element.explanation, inline_math=True))
        return ElementOutline(
            kind=element.type,
            title="",
            lines=tuple(lines),
            answer=tuple(answer),
        )

    kind = getattr(element, "type", "unknown")
    if not isinstance(element, UnknownElement) and isinstance(kind, str):
        from app.ports.registry import installed

        block = installed().blocks.get(kind)
        if block is not None:
            try:
                result = block.outline(element)
            except Exception as exc:
                # Không ghi lời báo lỗi: nó có thể chép lại nội dung slide.
                logger.warning("Hàm outline của khối %s bị lỗi %s", kind, type(exc).__name__)
            else:
                if isinstance(result, ElementOutline):
                    return result
                logger.warning("Hàm outline của khối %s không trả về ElementOutline", kind)
    return _fallback_outline(element, str(kind))
