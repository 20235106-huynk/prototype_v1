# Plan: trang-tai-lieu
## Goal
Trang Tài liệu có bố cục như phác họa .work/trang-tai-lieu/phac-hoa-4.html: danh sách trang bên trái, trang sách ở giữa, cài đặt bên phải. Cột phải đổi theo môn: loại tiết, chia thời gian, sức học, tùy chọn riêng. Core vẽ theo dữ liệu gói, không viết tên môn trong code.
## Steps
1. Mở phác họa bằng trình đọc file và đọc kỹ cấu trúc cột phải, thứ tự ô, chữ. Đọc apps/web/src/features/create-lecture/, lecture-workspace/PrepareStep.tsx, trang Slide và Lời đọc để dùng lại thanh trên, cột bên đóng mở được và kích thước cột đang có. Kiểu dữ liệu: PackLessonType, PackOption, SubjectPackInfo, Lecture trong packages/design-system/src/types.
2. File hàm thuần pack-choices.ts: loại tiết đang chọn, tùy chọn hiện theo loại tiết, chia phút theo tỷ lệ (tổng luôn đúng bằng thời lượng), đổi số phút một hoạt động thì bù ở hoạt động khác, dọn lựa chọn khi đổi môn hoặc loại tiết, giá trị hiển thị mặc định. Phải khớp quy tắc máy chủ trong apps/api/app/domains/lectures/pack_choices.py. Chỉ gửi số phút khi giáo viên đã tự chỉnh, chỉ gửi tùy chọn khác mặc định.
3. LessonValues, lessonFromLecture, lessonToPayload, bản nháp và so sánh xung đột nhận thêm lesson_type_id, activity_minutes, ability_level, pack_options. Bài cũ và gói không có loại tiết vẫn chạy, chỉ không hiện các ô đó.
4. Danh sách môn chưa tải xong hoặc gói của bài đã bị rút: không xóa lựa chọn đang lưu.
5. Dựng giao diện cho cả tạo bài mới và sửa bài cũ, dùng chung component. Cột trái: danh sách số trang đang có (chưa làm ảnh thu nhỏ), khoảng trang đang chọn được tô. Cột giữa: PagePreview hiện có, ô từ trang đến trang, hai nút "Bắt đầu từ trang này", "Kết thúc ở trang này". File không chia trang thì ẩn cột trái. Chưa có tài liệu thì hiện chỗ kéo thả như phác họa.
6. Giữ mọi chức năng đang có: chọn bài trong chương trình, đọc thêm trang, học liệu cũ, tải nhiều ảnh, cảnh báo thiếu nội dung, xung đột 409, ô "Duyệt dàn ý trước khi soạn slide", một nút Tạo slide có giá credit.
7. Trang vừa khung 1440×900 và 1366×768, không cuộn cả trang; chỉ cột cuộn bên trong khi thật cần. Ít nút, không thêm dòng chú thích thừa. Dùng màu và component ở src/ui, không thêm màu mới. Không làm bố cục điện thoại mới, chỉ giữ cho cột xếp dọc khi hẹp như hiện nay.
8. Test node --test cho pack-choices.ts và payload. Sửa apps/e2e nếu bộ chọn cũ không còn đúng.
## Files
- apps/web/src/
- apps/e2e/
- packages/design-system/src/types/
## Locked
- apps/web/src/features/slide-studio/
- packages/design-system/src/tokens/
## Check
cd apps/web && npx tsc --noEmit
