"""Test trọn vòng dùng lại hình trong Kho Element."""

# TODO(PR-LIB-07): Tạo hình "cấu tạo ti thể" lần đầu thì gọi ImageGenService (usage_count = 1); bài
# sau dùng lại, không vẽ thêm, usage_count = 2.
# TODO(PR-LIB-07): Admin đặt hidden thì GET /elements không trả hình đó, bài sau để khung chờ và
# không tự vẽ.
# TODO(PR-LIB-07): Gắn visual_element_id có sẵn không trừ credit; tạo hình mới qua lần chạy image
# trừ 2.
