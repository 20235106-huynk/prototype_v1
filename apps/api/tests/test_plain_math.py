"""Đổi LaTeX thành chữ thường cho PowerPoint và PNG."""

import pytest

from app.media.element_outline import plain_math


@pytest.mark.parametrize(
    ("latex", "expected"),
    [
        (r"D = \{n \in \mathbb{N} \mid n < 20\}", "D = {n ∈ ℕ | n < 20}"),
        (r"\mathbb{N}\subset\mathbb{Z}\subset\mathbb{Q}\subset\mathbb{R}", "ℕ⊂ℤ⊂ℚ⊂ℝ"),
        (r"n \vdots 2", "n ⋮ 2"),
        (r"\mathbb{R} \setminus \{1\}", "ℝ ∖ {1}"),
        (r"T \not\subset S", "T ⊄ S"),
        (r"T \nsubseteq S", "T ⊈ S"),
        (r"a \not= b", "a ≠ b"),
        (r"A \cap B = \varnothing", "A ∩ B = ∅"),
        (r"\overrightarrow{AB}", "AB"),
        (r"\sin x", "sin x"),
        (r"\lenhla x", "lenhla x"),
    ],
)
def test_symbols_are_readable(latex: str, expected: str):
    assert plain_math(latex) == expected
