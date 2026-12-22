# Quyết định 005: Soạn bài theo từng bước, slide là chính, video là nhánh tùy chọn

## Vấn đề gặp phải
Luồng ban đầu nhận tài liệu, trừ hết credit rồi chạy một mạch tới video. Giáo viên chỉ được sửa khi mọi thứ đã xong, nên chỉ cần dàn ý sai là hình, giọng đọc và video đều phải làm lại.

Dữ liệu cũng bị dồn chung một chỗ: bản ghi `lecture_jobs` vừa giữ nội dung vừa giữ tiến độ. Hậu quả là một lần xuất lại bị lỗi khiến cả bài mang trạng thái `failed`.

Trong khi đó, người dùng chính là giáo viên cần slide để đứng lớp. Video quan trọng, nhưng không phải bài nào cũng cần.

## Lựa chọn của dự án
1. Chia luồng thành ba bước chuẩn bị, duyệt dàn ý và sửa slide, sau đó rẽ hai nhánh đứng lớp và gửi học sinh. Ai không muốn duyệt dàn ý thì có nút "Tạo nhanh".
2. Tách bài giảng (`lectures`, giữ nội dung) khỏi lần chạy (`lecture_jobs`, giữ tiến độ, chi phí và lỗi).
3. Tính phí theo từng lần chạy, lần nào lỗi thì hoàn tiền lần đó. Cập nhật video có phí, tính theo phần phải làm lại.
4. Chỉ viết lời đọc (`narration_script`) khi giáo viên chọn làm video, và tách nó khỏi ghi chú đứng lớp (`speaker_notes`).
5. Chỉ tạo hình AI khi tài liệu và hệ thống đều không có hình, và giáo viên đã bấm tạo. Trước đó slide để khung chờ.
6. Slide đổi thì hệ thống tính phần video bị ảnh hưởng và chỉ làm lại lời đọc, giọng đọc của phần đó. Còn lời đọc cũ thì chưa dựng video.
7. Chương trình dạy do người dùng nạp và duyệt. Tiêu chuẩn môn học là dữ liệu sửa được, không viết cứng trong code.

## Đánh đổi
- Giáo viên phải bấm nhiều hơn trước. "Tạo nhanh" bù lại một phần.
- Phải thêm bảng, đổi API và viết lại phần web tương ứng.
- Slide và video có lúc lệch nhau, nên hệ thống phải báo "Video đang là bản cũ".

Chi tiết: [11-user-flow.md](../11-user-flow.md).
