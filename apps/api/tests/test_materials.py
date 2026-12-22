"""Test upload học liệu và chia mục sec_XX."""

# TODO(PR-TEST-04): Viết hàm tạo file mẫu trong RAM: .md, .docx (đoạn văn + bảng), .pptx (2 slide +
# ghi chú), .pdf (trên 60 ký tự chữ), .png. Không commit file nhị phân.
# TODO(PR-TEST-04): Upload từng loại: PDF có chữ thì ocr_used = False, PNG thì True; mục sec_01,
# sec_02 đúng thứ tự.
# TODO(PR-TEST-04): File .exe trả 400, file không có chữ trả 422, file quá 25 MB trả 413.
# TODO(PR-PIPE-02): PDF scan nhiều trang đi từ processing sang ready sau khi worker chạy xong.
