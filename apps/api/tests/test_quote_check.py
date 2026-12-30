"""Kiểm tra bộ đối chiếu trích dẫn nguyên văn dùng chung (lecture_packs.shared.quotes)."""

import time
import unicodedata

import pytest
from lecture_packs.shared.quotes import SourceIndex, check_quote, normalize_text, phrase_in_text

SOURCE = (
    "## Văn bản mẫu\n\n"
    "**CHƯƠNG I**\n\n"
    "Trời xanh mây trắng nắng vàng\n"
    "Dòng sông uốn lượn ngang làng quê xưa\n\n"
    "Bến đò lặng lẽ trong mưa\n\n"
    "Trong cuốn sử biên niên dài hàng trăm trang, tác giả ghi chép rất cẩn thận về đời sống\n"
    "cư dân vùng đồng bằng châu thổ. “Đất nước – cội nguồn của muôn dân”, bản khắc ghi rõ."
)


@pytest.mark.parametrize(
    "quote",
    [
        "Trời xanh mây trắng nắng vàng",
        "TRỜI XANH MÂY TRẮNG NẮNG VÀNG",
        "Trời xanh   mây trắng\tnắng vàng",
        "Trời xanh mây trắng nắng vàng,",
        '"Trời xanh mây trắng nắng vàng."',
        "Chương I",
        "Trời xanh mây trắng nắng vàng / Dòng sông uốn lượn ngang làng quê xưa",
        "cư dân vùng đồng bằng châu thổ",
        "tác giả ghi chép rất cẩn thận về đời sống cư dân vùng đồng bằng châu thổ",
        '"Đất nước - cội nguồn của muôn dân"',
        "tác giả ghi chép ... vùng đồng bằng châu thổ",
        "tác giả ghi chép […] vùng đồng bằng châu thổ…",
        "tác giả ghi chép (...) bản khắc ghi rõ",
    ],
)
def test_harmless_differences_are_accepted(quote: str):
    assert check_quote(quote, SOURCE).status == "exact"


def test_nfc_and_nfd_unicode_match():
    nfd_quote = unicodedata.normalize("NFD", "Dòng sông uốn lượn ngang làng quê xưa")
    assert check_quote(nfd_quote, SOURCE).status == "exact"


def test_old_and_new_vietnamese_tone_marks_match():
    src = "Nước hoà bình, sức khoẻ dồi dào, lòng thuỷ chung và toà nhà cổ."
    q = "Nước hòa bình, sức khỏe dồi dào, lòng thủy chung và tòa nhà cổ."
    assert check_quote(q, src).status == "exact"
    assert normalize_text("hoà khoẻ thuỷ") == normalize_text("hòa khỏe thủy")


def test_ellipsis_requires_segments_in_order():
    assert check_quote("cư dân ... tác giả ghi chép", SOURCE).status == "mismatch"


def test_changed_word_is_mismatch():
    res = check_quote("Dòng sông uốn lượn ngang phố quê xưa", SOURCE)
    assert res.status == "mismatch"
    assert "phố quê xưa" in res.segment


def test_joined_short_capitalized_lines_are_flagged():
    res = check_quote(
        "Trời xanh mây trắng nắng vàng Dòng sông uốn lượn ngang làng quê xưa", SOURCE
    )
    assert res.status == "joined_lines"


def test_quote_with_its_own_line_breaks_is_exact():
    res = check_quote(
        "Trời xanh mây trắng nắng vàng\nDòng sông uốn lượn ngang làng quê xưa", SOURCE
    )
    assert res.status == "exact"


def test_wrapped_prose_is_not_flagged_as_joined_lines():
    res = check_quote(
        "tác giả ghi chép rất cẩn thận về đời sống cư dân vùng đồng bằng châu thổ", SOURCE
    )
    assert res.status == "exact"


def test_phrase_in_text_ignores_case_and_tones():
    assert phrase_in_text("Hoà bình", "Khát vọng hòa bình của nhân dân")
    assert not phrase_in_text("chiến tranh", "Khát vọng hòa bình của nhân dân")


def test_empty_source_never_reports_mismatch():
    assert check_quote("Câu bất kỳ", "   \n  ").status == "exact"


def test_large_document_runs_quickly():
    # Tài liệu ~200.000 chữ cái/ký tự: xây chỉ mục và so nhiều câu phải dưới 2 giây.
    paragraph = (
        "Những trang sử chép lại hành trình mở cõi phương Nam với biết bao gian khó và bền bỉ "
        "của cha ông qua nhiều thế hệ nối tiếp nhau.\n"
    )
    large_source = paragraph * 1600 + "\nMốc sự kiện năm 1945 mở ra kỷ nguyên độc lập.\n"
    assert len(large_source) > 200_000

    started = time.perf_counter()
    index = SourceIndex.from_text(large_source)
    assert index.check_quote("Mốc sự kiện năm 1945 mở ra kỷ nguyên độc lập").status == "exact"
    assert index.check_quote("Mốc sự kiện năm 1954 mở ra kỷ nguyên độc lập").status == "mismatch"
    assert (
        index.check_quote("hành trình mở cõi (...) kỷ nguyên độc lập").status == "exact"
    )
    elapsed = time.perf_counter() - started
    assert elapsed < 2.0, f"Quá chậm với tài liệu 200k ký tự: {elapsed:.2f}s"
