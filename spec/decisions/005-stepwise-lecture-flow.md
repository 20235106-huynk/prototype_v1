# Quyết định 005: Soạn bài theo từng bước, slide là chính, video là nhánh tùy chọn

## Vấn đề gặp phải
Luồng ban đầu nhận tài liệu, trừ hết credit rồi chạy một mạch tới video. Giáo viên chỉ được sửa khi mọi thứ đã xong, nên chỉ cần dàn ý sai là hình, giọng đọc và video đều phải làm lại.

Dữ liệu cũng bị dồn chung một chỗ: bản ghi `lecture_jobs` vừa giữ nội dung vừa giữ tiến độ. Hậu quả là một lần xuất lại bị lỗi khiến cả bài mang trạng thái `failed`.

Trong khi đó, người dùng chính là giáo viên cần slide để đứng lớp. Video quan trọng, nhưng không phải bài nào cũng cần.

## Lựa chọn của dự án
1. Chia luồng thành ba bước chuẩn bị, duyệt dàn ý và sửa slide, sau đó rẽ hai nhánh đứng lớp và gửi học sinh. Bấm sang bước dàn ý thì đề xuất dàn ý ngay. Ai không muốn duyệt dàn ý thì có nút "Tạo nhanh" (thu luôn 10 credit ngay từ đầu trong một lần chạy nối liền dàn ý + slide). *Cập nhật 2026-12-29: hai nút gộp thành một nút **Tạo slide** kèm ô chọn **Duyệt dàn ý trước khi soạn slide**.*
2. Tách bài giảng (`lectures`, giữ nội dung, lưu nháp sớm kể cả khi đang chờ đọc OCR) khỏi lần chạy (`lecture_jobs`, giữ tiến độ, chi phí và lỗi). Khóa sửa theo đúng phạm vi đang chạy (tạo hình hay viết lại một slide chỉ khóa đúng các slide đó) và tách khôi phục hai cấp (`deck_previous_json` cho cả bộ, `previous_slide` cho từng slide lẻ).
3. Tính phí theo từng lần chạy, lần nào lỗi thì hoàn tiền lần đó. Hạn mức miễn phí (đề xuất dàn ý, viết lời đọc, nghe thử, tách chương trình) tính theo tài khoản mỗi ngày để không bị lách qua nhân bản bài, và khi vượt hạn mức ngày vẫn cho chạy tiếp với 1 credit thay vì khóa cứng.
4. Chỉ viết lời đọc (`narration_script`) khi giáo viên chọn làm video, và tách nó khỏi ghi chú đứng lớp (`speaker_notes`).
5. Chỉ tạo hình AI khi tài liệu, hình vẽ TikZ và kho đều không có hình, và giáo viên đã bấm tạo (báo rõ trước khi tạo là hình sẽ vào kho chung của môn). Trước đó slide để khung chờ và có thể gỡ hình bất cứ lúc nào.
6. Khi bước trước đổi (thông tin tiết dạy, dàn ý, chữ/hình khoa học trên slide, tùy chọn video), hệ thống báo rõ bước sau đã cũ (`outline_outdated`, `slides_outdated`, lời đọc cần xem lại, `video_outdated`) và khi cập nhật video chỉ làm lại phần bị ảnh hưởng.
7. Mở rộng lên 7 gói môn học mặc định sát trường học Việt Nam (tách riêng Sinh–Địa và Văn–Sử), hỗ trợ gộp nhiều ảnh chụp trang sách thành một học liệu, và cho nạp chương trình dạy (kể cả `.xlsx`) với tiêu chuẩn môn học là dữ liệu sửa được.

## Đánh đổi
- Giáo viên đi qua nhiều bước rõ ràng hơn trước; bù lại bằng việc tự chạy dàn ý ngay khi qua bước 2 và nút "Tạo nhanh".
- Phải quản lý các dấu vết đồng bộ (`outline_source_hash`, `slides_source_hash`, `narration_source_hash`, `input_hash`) để báo đúng chỗ bị cũ mà không lùi trạng thái bài giảng.
- Công thức Toán và hình khoa học trong file PowerPoint xuất ra dạng ảnh PNG sắc nét (kèm mã gốc ở Notes) để không lỗi hiển thị, đổi lại muốn sửa công thức hay thông số hình thì sửa trên web.

Chi tiết: [11-user-flow.md](../11-user-flow.md).
