import fitz


def _variant(name, target=None, drop=False, actual=False):
    with fitz.open() as doc:
        page = doc.new_page()
        if drop:
            page.insert_font(fontname="F0", fontbuffer=fitz.Font("cjk").buffer)
            page.insert_text((50, 100), "abc###", fontname="F0")
        else:
            page.insert_text((50, 100), "abc###", fontname="helv")
        [font] = page.get_fonts()
        if drop:
            doc.xref_set_key(font[0], "ToUnicode", "null")
        if target:
            cmap = (
                "/CIDInit /ProcSet findresource begin 12 dict begin begincmap "
                "1 begincodespacerange <00> <FF> endcodespacerange "
                "2 beginbfrange <20> <22> <0020> <24> <7E> <0024> endbfrange "
                f"1 beginbfchar <23> <{target}> endbfchar endcmap end end"
            )
            xref = doc.get_new_xref()
            doc.update_object(xref, "<<>>")
            doc.update_stream(xref, cmap.encode())
            doc.xref_set_key(font[0], "ToUnicode", f"{xref} 0 R")
        if actual:
            [content] = page.get_contents()
            body = doc.xref_stream(content)
            doc.update_stream(
                content, b"/Span <</ActualText <FEFFFFFDFFFDFFFD>>> BDC " + body + b" EMC"
            )
        data = doc.tobytes()
    with fitz.open(stream=data) as doc:
        print(name, ascii(doc[0].get_text()))


def test_print_variants():
    _variant("d800", target="D800")
    _variant("ffff", target="FFFF")
    _variant("fffd2", target="FFFDFFFD")
    _variant("drop", drop=True)
    _variant("actual", actual=True)
    raise AssertionError("in ket qua")
