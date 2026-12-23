import fitz


def test_print_fonts():
    sample = "Định luật mục gia tốc ∑ ∫ ℝ ≤ aᵢ² " + "".join(map(chr, (0xFFFD, 0xE000, 0xF0B7)))
    for name in ("cjk", "notos", "tiro", "figo", "helv", "math"):
        try:
            with fitz.open() as doc:
                page = doc.new_page()
                page.insert_font(fontname="F0", fontbuffer=fitz.Font(name).buffer)
                page.insert_text((50, 100), sample, fontname="F0", fontsize=10)
                print(name, ascii(page.get_text()))
        except Exception as error:
            print(name, "error", error)
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_htmlbox(fitz.Rect(50, 50, 545, 400), f"<p>{sample}</p>")
        print("htmlbox", ascii(page.get_text()))
    raise AssertionError("in ket qua")
