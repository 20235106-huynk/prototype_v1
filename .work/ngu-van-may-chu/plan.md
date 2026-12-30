# Plan: ngu-van-may-chu
## Goal
Phần máy chủ của gói Ngữ văn (mã `literature`): bản khai, lệnh thêm cho AI, hai khối slide riêng, kiểm tra trích dẫn đúng nguyên văn. Người khác đang làm phần giao diện của hai khối, đừng đụng file .ts, .tsx.
## Dữ liệu hai khối (chung cho cả hai phần, mẫu ở lecture_packs/literature/samples.json)
- literature.annotated_excerpt: title? (tối đa 160 chữ), author? (160), lines: 1 đến 16 dòng, mỗi dòng tối đa 600 chữ, dòng trống để ngắt khổ nhưng phải có ít nhất một dòng có chữ; notes: 0 đến 6 mục {target: cụm từ trong đoạn trích, tối đa 160 chữ; text: chú giải, tối đa 300 chữ}, cả hai không được trống.
- literature.checklist: title? (160), items: 1 đến 8 tiêu chí, mỗi mục 1 đến 200 chữ.

## Steps
1. Đọc spec/decisions/008-subject-pack-ports.md, app/ports/contract.py, gói mẫu packages/subject-packs/lecture_packs/math, tests/test_literature_pack.py, tests/test_ports_blocks.py. Tham khảo .work/ngu-van-may-chu/nghien-cuu.md.
2. literature/manifest.json. Tên "Ngữ văn". Loại tiết (nhãn, tỷ lệ, vai trò): reading "Đọc hiểu": Khởi động 15 opening, Khám phá văn bản 50 knowledge, Tổng kết 20 practice, Kết nối 15 application. vietnamese "Tiếng Việt": Ngữ liệu 15, Quy tắc 25, Thực hành bài tập 45, Viết ngắn 15. writing "Viết": Kiểu bài và mẫu 15, Quy trình, lập dàn ý 30, Viết đoạn, bài 40, Bảng kiểm 15. speaking "Nói – nghe": Xác định đề tài 10, Chuẩn bị 20, Trình bày và nghe 55, Phản hồi 15. review "Ôn tập": Khởi động 10, Hệ thống thể loại 35, Thực hành tổng hợp 45, Dặn dò 10. Bốn hoạt động luôn theo thứ tự opening, knowledge, practice, application.
   Tùy chọn: `guidance` "Cách dẫn dắt" single: open "Gợi mở" (mặc định), closed "Chốt sẵn ý", cho reading, review. `annotations` "Chú giải nghệ thuật" toggle bật, cho reading. `checklist` "Bảng kiểm đánh giá" toggle bật, cho writing, speaking.
   Hai năng lực: năng lực ngôn ngữ, năng lực văn học. required_inputs, required_outputs lấy phần Ngữ văn của gói cũ literature_history, bỏ phần Lịch sử. Màu minimal_slate, họa tiết editorial_lines. preferred_elements xếp hai khối mới và source_quote lên đầu.
   Quy tắc chung trong `teaching` dùng cho mọi loại tiết và mọi tùy chọn, nên không được trái với lựa chọn nào (ví dụ không bắt buộc có chú giải hay bảng kiểm ở đó).
3. literature/blocks.py: model Pydantic kế thừa ElementPart, hàm outline (giữ từng dòng thơ, chú giải ghi kèm cụm từ), prompt_example hợp lệ. AI gửi lines là một chuỗi thì tách theo xuống dòng.
4. lecture_packs/shared/quotes.py: so nguyên văn, viết chung để gói Lịch sử dùng lại, không nhắc tên môn. Bỏ khác biệt vô hại: NFC, hoa thường, khoảng trắng, dấu Markdown, kiểu ngoặc kép, kiểu gạch ngang, dấu câu ở hai đầu, dấu thanh kiểu cũ và mới (hoà và hòa, thuỷ và thủy), dấu / ngăn hai dòng thơ. Dấu lược (…, ..., [...], (...)) tách câu thành các đoạn, từng đoạn phải có trong tài liệu theo đúng thứ tự.
   Gộp hai dòng thơ thành một thì báo riêng: chỗ khớp vắt qua dấu xuống dòng của tài liệu, các dòng đó ngắn (tối đa 60 chữ cái) và dòng sau bắt đầu bằng chữ hoa. Văn xuôi bị ngắt dòng trong PDF thì không báo. Ưu tiên không báo sai. Phải chạy nhanh với tài liệu 200.000 chữ (core dừng sau 5 giây), không dùng regex dễ bị chậm theo cấp số nhân.
5. literature/hooks.py: before_outline, chapter_prompt theo loại tiết, vai trò của phần và tùy chọn. Nói rõ: chỉ trích nguyên văn, thiếu văn bản thì để trống, không tự viết thơ văn. Gợi mở thì đặt câu hỏi, không áp cảm nhận sẵn. after_chapter kiểm tra source_quote và annotated_excerpt; mỗi khối tối đa một Issue về nguyên văn (nêu câu đầu tiên bị lệch) và một Issue về chú giải ngoài đoạn trích.
6. Đăng ký trong lecture_packs/__init__.py sau Toán. Viết thêm test riêng cho shared/quotes.py ở apps/api/tests/test_quote_check.py, có test tài liệu dài.
7. spec/05 mục 3, spec/11 mục chọn môn, spec/decisions/008: ghi ngắn gói thứ hai và thư mục shared.
## Files
- packages/subject-packs/lecture_packs/__init__.py
- packages/subject-packs/lecture_packs/literature/
- packages/subject-packs/lecture_packs/shared/
- apps/api/tests/test_quote_check.py
- spec/05-document-and-lecture-pipeline.md
- spec/11-user-flow.md
- spec/decisions/008-subject-pack-ports.md
## Locked
- apps/api/tests/test_literature_pack.py
- packages/subject-packs/lecture_packs/literature/samples.json
- packages/subject-packs/lecture_packs/literature/blocks.test.mjs
- apps/api/app/
## Check
uvx ruff check --config apps/api/pyproject.toml apps/api packages/subject-packs
