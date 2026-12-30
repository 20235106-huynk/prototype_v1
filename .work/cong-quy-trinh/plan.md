# Plan: cong-quy-trinh
## Goal
Core gọi bảy cổng quy trình của gói môn quanh các bước dàn ý, soạn slide, lời đọc. Chưa cắm gói nào thì mọi thứ chạy y như cũ.
## Steps
1. Đọc spec/decisions/008-subject-pack-ports.md, app/ports/contract.py, app/ports/registry.py, tests/test_ports_runner.py.
2. Viết app/ports/runner.py: `PORT_TIMEOUT_SEC = 5.0` và `async def run_port(pack_id, port, ctx, *args)`. Tìm gói trong `installed().subjects`; không có thì trả kết quả của `SubjectHooks` gốc. Chạy hàm bằng `asyncio.to_thread` có giới hạn thời gian; đưa bản chép sâu của các đối tượng pydantic. Lỗi, quá giờ, trả sai kiểu: ghi log (không ghi nội dung tài liệu) và trả giá trị mặc định. Không nuốt CancelledError.
3. Thêm `pack_context(lecture) -> PackContext` (đọc title, grade_level, duration_minutes, objectives, language, lesson_type_id, pack_options). Tạo context trước `db.commit()` để không chạm database sau đó.
4. Gắn vào composer.py:
   - propose_outline: `before_outline` SAU `await db.commit()`; `text` nối vào cuối lệnh lập dàn ý, `warnings` ghi vào nhật ký bằng _log_step. `after_outline` sau sanitize_outline, kết quả ghi vào nhật ký.
   - _build_chapter / _draft_chapter_slides: gọi `chapter_prompt` MỘT lần cho mỗi phần (không gọi lại ở mỗi lượt soạn), nối `text` vào cuối system prompt. Áp dụng cả cho rewrite_slide.
   - _finish_chapter: `after_chapter` sau mark_ai_questions. Mỗi Issue có index hợp lệ: thêm message vào grounding_issues của slide đó và đặt grounding_status = "needs_review". Issue không có index hoặc index sai thì chỉ ghi nhật ký. Không đụng slide "manual".
   - write_slides: `after_deck` sau khi dựng SlideDeckSpec, chỉ ghi nhật ký.
   - write_narration: `narration_prompt` nối vào cuối system prompt, `after_narration` sau khi có lời đọc, chỉ ghi log ứng dụng (chưa có chỗ hiện cho giáo viên). Giữ nguyên nhánh mock.
5. Chữ gói thêm vào lệnh phải nằm trong một mục riêng, ví dụ "Yêu cầu riêng của môn:". Trống thì lệnh không đổi một ký tự nào.
6. Viết tests/test_ports_pipeline.py: gói giả cắm bằng use_modules; kiểm tra từng cổng được gọi đúng lúc, đúng số lần, chữ thêm có trong lệnh gửi AI, Issue gắn đúng slide, và khi không cắm gói thì lệnh giống hệt. Xem test_ai_elements.py, test_composer_loop.py để biết cách giả client AI.
## Files
- apps/api/app/ports/runner.py
- apps/api/app/domains/lectures/composer.py
- apps/api/tests/test_ports_pipeline.py
## Locked
- apps/api/tests/test_ports_runner.py
- apps/api/tests/test_ports.py
- apps/api/app/ports/contract.py
- apps/api/app/ports/registry.py
## Check
uvx ruff check apps/api
