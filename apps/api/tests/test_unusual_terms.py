"""Dò và thay đúng cả cụm: đơn vị, chữ viết tắt có dấu chấm, ký hiệu (pipe16-detect)."""

import pytest

from app.domains.pronunciations.text import (
    PronunciationEntry,
    apply_pronunciations,
    find_unusual_terms,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Tốc độ 20 km/h, gia tốc 9,8 m/s², nồng độ 18 g/mol.", ["km/h", "m/s²", "g/mol"]),
        ("So sánh ADN/ARN ở nam/nữ.", ["ADN", "ARN"]),
        ("Đi từ TP.HCM ra Huế. Có ATP. ADN thì khác.", ["TP.HCM", "ATP", "ADN"]),
        ("Phân tử ADN.Sau đó tách ra.", ["ADN"]),
        ("Đun tới 25°C, rồi 30 °C.", ["°C"]),
        ("Góc α và số π ở điểm A, B.", ["α", "π"]),
    ],
)
def test_finds_whole_terms(text: str, expected: list[str]):
    assert find_unusual_terms(text) == expected


def test_known_symbol_terms_are_hidden_even_right_after_a_number():
    known = [
        PronunciationEntry("km/h", None),
        PronunciationEntry("°C", "độ xê"),
        PronunciationEntry("α", "an-pha"),
    ]
    assert find_unusual_terms("Tốc độ 20 km/h ở 25°C, góc α.", known) == []


def test_symbol_terms_are_replaced_right_after_a_number():
    entries = [
        PronunciationEntry("°C", "độ xê"),
        PronunciationEntry("%", "phần trăm"),
        PronunciationEntry("m/s²", "mét trên giây bình"),
    ]
    text = "Ở 25°C và 30 °C, tăng 20%, gia tốc 9,8 m/s²."
    assert apply_pronunciations(text, entries) == (
        "Ở 25 độ xê và 30 độ xê, tăng 20 phần trăm, gia tốc 9,8 mét trên giây bình."
    )


def test_symbol_term_marked_correct_keeps_the_text_unchanged():
    text = "Ở 25°C, tăng 20%."
    entries = [PronunciationEntry("°C", None), PronunciationEntry("%", None)]
    assert apply_pronunciations(text, entries) == text


def test_terms_starting_with_letters_keep_their_left_boundary():
    entries = [PronunciationEntry("C", "xê"), PronunciationEntry("m/s", "mét trên giây")]
    assert apply_pronunciations("AC, 5km/s và m/s", entries) == "AC, 5km/s và mét trên giây"


@pytest.mark.parametrize(
    "text",
    ["Tốc độ 20 km/h ở 25°C, góc α.", "Gia tốc 9,8 m/s² tại TP.HCM."],
)
def test_every_found_term_can_be_replaced(text: str):
    for term in find_unusual_terms(text):
        assert "đã thay" in apply_pronunciations(text, [PronunciationEntry(term, "đã thay")])
