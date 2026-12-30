# Plan: cong-tuy-chon
## Goal
API nhận, kiểm tra, lưu và trả loại tiết, số phút từng hoạt động, sức học, tùy chọn của môn. Dàn ý đi theo loại tiết giáo viên chọn. Bài cũ và yêu cầu cũ chạy y như trước.
## Steps
1. Đọc spec/decisions/008-subject-pack-ports.md, app/ports/contract.py (SubjectManifest, PackOption.accepts, options_for), tests/test_ports_lecture.py. Cột đã có sẵn trong Lecture và migration 0014.
2. schemas.py: CreateLectureRequest, UpdateLectureRequest, LectureDetail thêm `lesson_type_id`, `activity_minutes`, `ability_level` (Literal "support" | "standard" | "advanced"), `pack_options`. Giá trị trong pack_options phải giữ đúng kiểu (True không thành 1, "3" không thành 3). Giới hạn kích thước. SubjectPackResponse thêm `lesson_types` và `options` (mặc định rỗng) lấy từ manifest của gói đang cắm có cùng mã.
3. File mới app/domains/lectures/pack_choices.py: hàm thuần kiểm tra và làm sạch lựa chọn.
   - Không có gói đang cắm: chỉ nhận giá trị trống. Sai thì lỗi 422 bằng `invalid()` như các chỗ khác, lời báo tiếng Việt.
   - activity_minutes chỉ chứa mã hoạt động của loại tiết đang chọn, mỗi số >= 0, tổng bằng duration_minutes.
   - Khi sửa bài: chỉ kiểm tra phần liên quan tới trường được gửi. Đổi môn: xóa loại tiết, số phút, tùy chọn nếu không gửi kèm; sức học giữ nguyên. Đổi loại tiết: xóa số phút và bỏ tùy chọn không còn hợp. Đổi thời lượng: chia lại số phút theo tỷ lệ cũ bằng `apportion`. Gói đã bị rút: sửa trường khác vẫn được, giữ nguyên dữ liệu.
   - Khi tạo bài từ chương trình, thời lượng có thể được điền từ chương trình: kiểm tra sau bước điền đó.
4. outline_rules.py: `lesson_structure_of` nhận thêm khung của loại tiết đã chọn, ưu tiên cao nhất, trước khung của chương trình. role → activity, label giữ nguyên; có activity_minutes thì time_share = số phút / thời lượng. Loại tiết không còn tồn tại thì như chưa chọn. Dùng ở composer.propose_outline và lecture_view nếu ở đó có dùng khung.
5. source.py outline_source_hash: chỉ thêm khóa khi giá trị khác mặc định, để hash của bài cũ không đổi. Không đưa pack_version vào.
6. composer.py: sức học khác "standard" thì thêm một câu vào lệnh lập dàn ý và lệnh soạn slide ("support": đi chậm, nhiều ví dụ từng bước; "advanced": ít nhắc lại, thêm bài vận dụng cao). "standard" thì lệnh không đổi một ký tự.
7. duplicate.py: chép các cột mới. workers/runs/slides.py: ghi pack_version của gói đang cắm (None nếu không có) khi lưu bộ slide mới, trong cùng giao dịch finish_run.
8. packages/design-system/src/types: thêm các trường tương ứng vào Lecture, CreateLecturePayload, UpdateLecturePayload và kiểu gói môn. Sửa dữ liệu mẫu ở web nếu tsc báo thiếu.
9. spec/11-user-flow.md: thêm ngắn gọn các lựa chọn này vào bước tạo bài và quy tắc dàn ý bị cũ.
## Files
- apps/api/app/domains/lectures/
- apps/api/app/workers/runs/slides.py
- packages/design-system/src/types/
- apps/web/src/
- spec/11-user-flow.md
## Locked
- apps/api/tests/
- apps/api/app/ports/
- apps/api/alembic/
## Check
uvx ruff check apps/api
