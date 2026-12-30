# Plan: goi-toan
## Goal
Gói Toán (mã `math`) là module cắm qua cổng: hiện thành môn "Toán", quyết định cách dạy, loại tiết, tùy chọn, lệnh thêm cho AI và bước kiểm tra sau khi soạn. Không sửa lõi theo tên môn.
## Steps
1. Đọc spec/decisions/008-subject-pack-ports.md, app/ports/contract.py (có `Teaching` mới), app/ports/registry.py, tests/test_math_pack.py. Tham khảo dữ liệu ở .work/goi-toan/nghien-cuu.md.
2. app/ports/registry.py: build_registry kiểm tra các tên trong `teaching` (khối có sẵn hoặc khối của chính các gói, loại hình, bố cục, màu, họa tiết) và ném PortError. Import trong hàm nếu có vòng lặp.
3. app/domains/lectures/packs.py: chuyển gói đang cắm thành SubjectPack (source "builtin"), standards.lesson_structure lấy từ loại tiết đầu tiên. Gói đang cắm đứng trước trong danh sách; trùng mã với gói cũ thì gói đang cắm được dùng. find_subject_pack, list_available_packs, chỗ chặn sửa và xóa trong routes_packs.py đều phải biết. BUILTIN_SUBJECT_PACKS giữ nguyên 7 gói cũ. Không dựng lại gói ở mỗi lần gọi nếu tốn.
4. packages/subject-packs/lecture_packs/math/: `manifest.json`, `hooks.py`, `__init__.py` (MODULE). Đăng ký trong lecture_packs/__init__.py. pyproject phải gói cả file json.
   - Loại tiết và tỷ lệ: Bài mới (new_lesson): Mở đầu 10 opening, Kiến thức mới 40 knowledge, Luyện tập 35 practice, Vận dụng 15 application. Luyện tập (practice): Nhắc công thức 10 opening, Chữa mẫu 20 knowledge, Luyện dạng 55 practice, Chốt lỗi 15 application. Ôn tập (review): Khởi động 10, Hệ thống hóa 35, Luyện đề 45, Tổng kết 10. Trải nghiệm (experience): Giao việc 10, Hướng dẫn 20, Thực hành đo, tính 55, Báo cáo 15.
   - Tùy chọn, chỉ cho new_lesson, practice, review: `exercises` "Số bài tập" number 0..20 mặc định trống (tự động); `worked_solution` "Lời giải mẫu" single: steps "Từng bước" (mặc định), hint "Gợi ý hướng"; `pitfalls` "Nhắc lỗi hay sai" toggle mặc định bật.
   - Năm năng lực toán học theo chương trình 2018. Khối nên dùng, hình được vẽ, required_inputs, required_outputs lấy từ phần Toán của gói cũ stem_math_physics, bỏ phần Lí, Hóa.
5. hooks.py: before_outline nói cách lấy định nghĩa, định lí, công thức, ví dụ, bài tập theo loại tiết, và số bài tập nếu giáo viên đặt. chapter_prompt đổi theo loại tiết, vai trò của phần và tùy chọn. Giá trị tùy chọn thiếu thì dùng mặc định. Chữ ngắn, không lặp lại quy tắc core đã có trong composer.py, không trái với quy tắc "chỉ dùng nội dung có trong tài liệu".
6. after_chapter trả Issue tiếng Việt ngắn, nói rõ thiếu gì. Hai bước kiểm tra, ưu tiên không báo sai hơn là bắt đủ:
   - Khối formula_legend có ký hiệu trong công thức mà chưa giải nghĩa. Tách LaTeX cẩn thận: bỏ lệnh, hàm (sin, log...), chữ trong \text, chỉ số dưới, số; nhận "a, b, c", "$t$ (t > 0)", tên đoạn thẳng AB, chữ Hi Lạp.
   - Công thức chính của slide có biến ở mẫu số, trong căn bậc chẵn hoặc trong logarit mà cả phần không nhắc điều kiện ("điều kiện", "tập xác định", ≠, ≥, >, \neq, \ge, \geq...). Mẫu số hoặc căn chỉ có số thì bỏ qua. Mỗi slide tối đa một Issue loại này.
7. Tự viết thêm test cho phần tách ký hiệu trong tests/test_math_checks.py.
8. spec/05-document-and-lecture-pipeline.md mục 3 và spec/11-user-flow.md: ghi ngắn môn Toán là gói mới đầu tiên.
## Files
- apps/api/app/ports/registry.py
- apps/api/app/domains/lectures/packs.py
- apps/api/app/domains/lectures/routes_packs.py
- apps/api/tests/test_math_checks.py
- packages/subject-packs/
- spec/05-document-and-lecture-pipeline.md
- spec/11-user-flow.md
## Locked
- apps/api/tests/test_math_pack.py
- apps/api/tests/test_ports.py
- apps/api/tests/test_ports_lecture.py
- apps/api/app/ports/contract.py
## Check
uvx ruff check apps/api
