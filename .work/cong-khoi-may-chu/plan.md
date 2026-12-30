# Plan: cong-khoi-may-chu
## Goal
Khối slide của gói môn (`BlockModule`) đi qua được phần máy chủ: kiểm tra, lưu, cho AI dùng, xuất PowerPoint, HTML, PNG. Gói bị rút thì khối vẫn giữ nguyên dữ liệu và hiện dạng chữ.
## Steps
1. Đọc spec/decisions/008-subject-pack-ports.md, app/ports/contract.py, app/ports/registry.py, tests/test_ports_blocks.py.
2. slide_spec.py: giữ nguyên union 19 khối. `keep_valid_elements` tra thêm `installed().blocks` (import trong hàm để khỏi vòng lặp). Tên có dấu chấm mà không có gói nào nhận thì giữ thành `UnknownElement` (giữ mọi trường khi model_dump, giới hạn khoảng 16 KB JSON, chỉ nhận dữ liệu JSON thuần). Tên lạ không có dấu chấm vẫn bỏ như cũ.
   Kiểu của SlideSpec.elements phải nhận được khối của gói mà JSON schema gửi cho AI không phình ra và mọi test cũ vẫn đúng.
3. element_outline.py: `outline_element` gọi `BlockModule.outline` cho khối của gói; hàm của gói lỗi, hoặc UnknownElement, thì gom mọi chuỗi trong dữ liệu (bỏ `type`) thành các dòng chữ.
4. visible_text, visible_elements và các chỗ khác đang phân nhánh theo 19 loại: khối của gói dùng chữ lấy từ outline. Soát bằng grep SLIDE_ELEMENT_MODELS, SlideElement, visible_elements, `match`/`isinstance` theo khối trong app/.
5. element_prompt.py: element_rule và filter_ai_elements nhận tên khối của gói, mẫu lấy từ `prompt_example`. AI không được tạo UnknownElement.
6. Tên khối hợp lệ ở schemas.py, packs.py, pack_assistant.py: chấp nhận thêm khối đang cắm.
7. Thêm test riêng vào tests/test_ports_block_exports.py cho PowerPoint, HTML, PNG và AI.
## Files
- apps/api/app/media/slide_spec.py
- apps/api/app/media/element_outline.py
- apps/api/app/media/pptx_exporter.py
- apps/api/app/media/slide_renderer.py
- apps/api/app/domains/lectures/element_prompt.py
- apps/api/app/domains/lectures/schemas.py
- apps/api/app/domains/lectures/packs.py
- apps/api/app/domains/lectures/pack_assistant.py
- apps/api/app/domains/lectures/standards_check.py
- apps/api/tests/test_ports_block_exports.py
## Locked
- apps/api/tests/test_ports_blocks.py
- apps/api/tests/test_ports.py
- apps/api/app/ports/contract.py
- apps/api/app/ports/registry.py
## Check
uvx ruff check apps/api
