"""Đo file Office (thật ra là file zip) sau giải nén, trước khi đưa cho thư viện đọc."""

import io
import re
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

# File tải lên tối đa 25 MB. Ảnh trong file Office đã nén sẵn nên gần như không phình thêm.
MAX_UNZIPPED_BYTES = 150 * 1024 * 1024
# XML nén rất tốt và khi đọc chiếm RAM gấp nhiều lần dung lượng, nên có mức riêng thấp hơn.
MAX_XML_BYTES = 30 * 1024 * 1024
# RAM tăng theo số thẻ và số thuộc tính hơn là theo dung lượng: đo được tới khoảng 500 byte mỗi
# thẻ và 250 byte mỗi thuộc tính. Tài liệu Word 300 trang với 3.000 công thức và 100 bảng có
# khoảng 720.000 thẻ, 590.000 thuộc tính. Mức này áp dụng riêng cho từng loại.
MAX_XML_ITEMS = 1_000_000
_CHUNK_BYTES = 64 * 1024
# Dấu BOM, số 0 (UTF-16) và khoảng trắng có thể đứng trước dấu "<" đầu tiên của XML.
_BEFORE_XML = b"\xef\xbb\xbf\xff\xfe\x00 \t\r\n"
_XML_DECLARATION = re.compile(rb"<\?xml\s.*?\?>", re.DOTALL)
_ENCODING = re.compile(rb"""encoding\s*=\s*["']([^"']*)""")
# Các kiểu này đều viết dấu "<" bằng đúng byte 0x3C (UTF-16 thêm byte 0), nên bộ đếm thẻ thấy hết.
_SAFE_ENCODING = re.compile(rb"utf-?8|utf-16|us-ascii|iso-8859-\d{1,2}|windows-125\d")


class UnzippedTooLargeError(ValueError):
    """File zip bung ra lớn hơn mức cho phép."""


def _check_encoding(start: bytes) -> None:
    """Chuẩn Office chỉ cho UTF-8 và UTF-16, nhưng vài phần mềm cũ ghi bảng mã 8 bit. Kiểu khác,
    như UTF-7, viết được dấu "<" thành các ký tự khác nên qua mặt được bộ đếm thẻ."""
    start = start.replace(b"\x00", b"")  # đưa UTF-16 về dạng ASCII
    if not re.match(rb"<\?xml\s", start):
        return  # không khai thì XML là UTF-8 hoặc UTF-16
    declaration = _XML_DECLARATION.match(start)
    encodings = _ENCODING.findall(declaration[0]) if declaration else [b""]
    if not all(_SAFE_ENCODING.fullmatch(encoding.lower()) for encoding in encodings):
        raise BadZipFile("Kiểu mã hóa chữ không dùng trong file Office.")


def check_unzipped_size(content: bytes) -> None:
    total = xml_total = tags = attributes = 0
    with ZipFile(io.BytesIO(content)) as archive:
        for entry in archive.infolist():
            # Chuẩn Office chỉ dùng hai kiểu này; zipfile không giới hạn được các kiểu nén khác.
            if entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                raise BadZipFile("Kiểu nén không dùng trong file Office.")
            # Dung lượng ghi trong zip có thể khai gian và zipfile dừng đọc theo số đó. Nới ra
            # để đếm tới hết dữ liệu thật; file khai gian sẽ bị lộ nhờ sai mã CRC. Thêm một lượt
            # đọc để file vượt mức chút ít vẫn được báo là quá lớn, không phải bị hỏng.
            entry.file_size = MAX_UNZIPPED_BYTES + _CHUNK_BYTES
            with archive.open(entry) as part:
                chunk = part.read(_CHUNK_BYTES)
                start = chunk.lstrip(_BEFORE_XML)
                is_xml = not start or start.startswith(b"<")
                if is_xml:
                    _check_encoding(start)
                while chunk:
                    total += len(chunk)
                    if is_xml:
                        xml_total += len(chunk)
                        tags += chunk.count(b"<")  # tính cả thẻ đóng
                        attributes += chunk.count(b"=")
                    if (
                        total > MAX_UNZIPPED_BYTES
                        or xml_total > MAX_XML_BYTES
                        or max(tags, attributes) > MAX_XML_ITEMS
                    ):
                        raise UnzippedTooLargeError
                    chunk = part.read(_CHUNK_BYTES)
