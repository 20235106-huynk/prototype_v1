# 09. Bảng Thuật Ngữ Dự Án (Glossary)

Bảng dưới đây thống nhất các khái niệm dùng chung giữa tài liệu, giao diện người dùng và tên biến/bảng trong code để mọi thành viên trong nhóm đọc hoặc trao đổi không bị lệch ý.

---

## 1. Tài liệu đầu vào & Sư phạm

| Thuật ngữ | Tên trong Code / Database | Giải thích dễ hiểu |
| :--- | :--- | :--- |
| **Học liệu (Material)** | `LearningMaterial` (`learning_materials`) | File gốc người dùng tải lên (`.pdf`, `.docx`, `.pptx`, ảnh chụp trang sách, `.md`, `.txt`) cùng phần chữ sạch đã bóc tách. |
| **Mục nội dung (`sec_XX`)** | `MaterialSection` (`material_sections`), `section_code` | Một đoạn nội dung được cắt theo tiêu đề của học liệu (tối đa ~3.000 ký tự), gán mã tuần tự `sec_01`, `sec_02`... kèm nhãn vị trí trang gốc (`Page 3`, `Slide 5`). |
| **Mục lục tóm tắt (Document Map)** | `MaterialIndexer.get_document_map()` | Danh sách tóm tắt ngắn (2 câu + từ khóa) của toàn bộ các `sec_XX` trong một tài liệu, giúp AI nắm trọn đầu–cuối sách dài chỉ trong ~1.500 token mà không bị cắt cụt phần cuối. |
| **Gói môn học (Subject Pack)** | `SubjectPack`, `BUILTIN_SUBJECT_PACKS`, `CustomSubjectPack` (`subject_packs`) | Bộ quy tắc soạn bài theo từng môn học (phương pháp dẫn dắt, bố cục ưu tiên, bảng màu mặc định và tiêu chí chấm bài). Hệ thống có sẵn 5 gói mặc định trong code và cho phép người dùng tự tạo thêm gói riêng lưu vào DB. |
| **Trợ lý tạo gói môn học** | `PackAssistantService` (`pack_assistant.py`), `POST /packs/generate-draft` | Dịch vụ gọi LLM tự host để biến vài dòng mô tả ngắn của giáo viên (tên môn, đối tượng học, mong muốn cách dạy) thành một bản nháp `SubjectPackDraft` đầy đủ để giáo viên duyệt và lưu lại. |
| **Thang nhận thức Bloom** | `BloomLevel` (`bloom_level`) | 6 bậc tiếp thu kiến thức gắn trên từng slide: `remember` (Nhận biết) → `understand` (Thông hiểu) → `apply` (Vận dụng) → `analyze` (Phân tích) → `evaluate` (Đánh giá) → `create` (Sáng tạo). |
| **Mô hình 5E / CDIO / PPP** | `pedagogical_framework` | Khung dẫn dắt bài học theo đặc thù môn: **5E** cho Toán–Lý–Hóa (Đặt vấn đề → Giải thích công thức → Giải mẫu), **CDIO** cho CNTT (Bài toán → Thiết kế → Code → Vận hành), **PPP + CEFR** cho Ngoại ngữ (Giới thiệu → Thực hành → Giao tiếp). |
| **Nguồn trích dẫn (Citation)** | `source_section_ids`, `source_citations` | Mã mục và số trang tài liệu gốc được in ở chân mỗi slide (ví dụ `sec_02 (Page 4)`) để giáo viên và người học đối chiếu trực tiếp, tránh nội dung tự suy diễn. |
| **Ghi chú cho người dạy** | `speaker_notes` | Gợi ý cách dẫn bài, điểm cần nhấn mạnh hoặc câu hỏi tương tác trên lớp; chỉ hiển thị ở khung dưới của bản trình chiếu HTML5, không đọc thành tiếng trong video. |
| **Lời thuyết minh (TTS Script)** | `narration_script` | Kịch bản lời nói tự nhiên dành riêng cho bộ đọc giọng AI (không chứa ký hiệu Markdown hay LaTeX thô; các công thức toán được viết ra thành chữ đọc). |

---

## 2. Giao diện & Thiết kế Slide (Design System)

| Thuật ngữ | Tên trong Code / Database | Giải thích dễ hiểu |
| :--- | :--- | :--- |
| **Biến màu ngữ nghĩa (UI Tokens)** | `--ds-*` trong `ui-tokens.css` | Hệ thống biến CSS định nghĩa màu theo vai trò (`bg-canvas`, `bg-surface`, `text-fg`, `border-border`, `bg-brand`...) giúp giao diện Web đổi mượt giữa chế độ Sáng (`light`) và Tối (`dark`). |
| **Đặc tả bộ Slide** | `SlideDeckSpec` (`deck_json`) | Cấu trúc JSON hoàn chỉnh của cả một bài giảng: tên bài, môn học, mục tiêu đầu ra, bảng màu `theme` và mảng các trang `slides`. |
| **Đặc tả từng tờ Slide** | `SlideSpec` | Dữ liệu của một trang chiếu đơn lẻ: số thứ tự, kiểu bố cục `layout`, tiêu đề, danh sách ý, công thức LaTeX, đoạn code, link ảnh minh họa, link âm thanh và lời đọc. |
| **Bảng màu Slide (Theme Preset)** | `ThemeTokens`, `themes.json` | 4 gói màu chuẩn của tờ slide: `academic_dark` (nền tối học thuật), `stem_blueprint` (xanh kỹ thuật làm nổi công thức), `modern_light` (nền sáng cho máy chiếu) và `minimal_slate` (xám dịu mắt). |
| **Kiểu bố cục (Slide Layout)** | `SlideLayout` (`layout`) | 8 cách sắp xếp nội dung trên khung 16:9: `title`, `bullets`, `two_column`, `image_split`, `visual_focus`, `formula_walkthrough`, `code_walkthrough`, `summary`. |
| **Khối thành phần chuyên môn (Domain Element)** | `SlideElement` (`elements`), `preferred_elements` | Các khối sư phạm chuyên biệt theo môn được vẽ bằng React/SVG/KaTeX bên trong tờ slide (như `theorem_box`, `formula_legend`, `code_spotlight`, `flow_diagram`, `vocab_card`, `dialogue_bubbles`, `timeline_strip`...). |
| **Kho Visual Element tái sử dụng** | `VisualElement` (`visual_elements`), `visual_element_id` | Thư viện hình họa/sticker không chứa chữ (ưu tiên PNG tách nền trong suốt `RGBA`) do model `FLUX.1` sinh ra và lưu trên R2/MinIO kèm vector `pgvector` để tìm kiếm và tái sử dụng cho các bài giảng sau. |
| **Khuôn phong cách vẽ theo môn** | `visual_style_prompt`, `background_motif` | Cấu hình gắn trên từng `SubjectPack` để khóa đồng nhất nét vẽ khi gọi AI sinh ảnh mới cho môn học đó và chọn họa tiết nền mờ đặc trưng của môn. |
| **Khung vẽ Slide dùng chung** | `<SlideCanvas />`, `<ResponsiveSlideViewport />` | Component React vẽ tờ slide chuẩn `1920×1080` trong `packages/design-system`, được dùng đồng thời để xem trước trực tiếp khi sửa trên trình duyệt và để xuất video MP4 bên Remotion. |
| **Tùy chọn xuất bản** | `RenderOptions` (`render_options`) | Nhóm cấu hình người dùng tùy chỉnh thêm cho Slide (bảng màu, số lượng slide, độ chi tiết, ẩn/hiện trích dẫn) và Video (tốc độ đọc, độ phân giải `720p`/`1080p`, hiệu ứng chuyển động, phụ đề). |

---

## 3. Tiến trình AI, Tính phí & Hạ tầng

| Thuật ngữ | Tên trong Code / Database | Giải thích dễ hiểu |
| :--- | :--- | :--- |
| **Tiến trình bài giảng** | `LectureJob` (`lecture_jobs`) | Bản ghi theo dõi trọn vòng đời một yêu cầu tạo bài giảng từ lúc xếp hàng (`queued`) qua các bước soạn nội dung, vẽ ảnh, đọc giọng cho tới khi hoàn tất (`completed`) hoặc báo lỗi (`failed`). |
| **Bộ soạn bài 3 bước** | `LectureComposer` (`composer.py`) | Quy trình phối hợp 3 vai trò LLM nối tiếp nhau: **Lên dàn ý** (`CurriculumArchitect`) → **Soạn slide bám nguồn** (`SubjectTeacher`) → **Kiểm tra chéo & chấm điểm** (`PedagogicalCritic`). |
| **Nhật ký biên soạn** | `AgentTraceEntry` (`agent_trace`) | Lịch sử từng bước soạn bài và điểm chấm kiểm tra chéo của AI, vừa bắn trực tiếp lên màn hình tiến độ vừa lưu lại trong DB để tiện kiểm tra chất lượng. |
| **Xuất lại nhanh (Fast Re-render)** | `rerender_lecture_job`, `PATCH /lectures/{id}/deck` | Luồng cập nhật lại file HTML5, giọng đọc TTS và video MP4 ngay từ nội dung giáo viên vừa chỉnh sửa trên web, bỏ qua hoàn toàn bước gọi LLM soạn bài. |
| **Sổ cái Credit (Credit Ledger)** | `CreditTransaction` (`credit_transactions`) | Bảng ghi lịch sử cộng/trừ hạn mức theo nguyên tắc chỉ ghi thêm (không cho sửa/xóa), đi kèm khóa dòng `SELECT ... FOR UPDATE` trên bảng `users` để chống trừ trùng và tự động hoàn tiền (`job_refund`) nếu job gặp sự cố. |
| **Luồng sự kiện SSE** | `GET /lectures/{id}/stream`, `EventSource` | Kết nối HTTP một chiều giữ mở từ máy chủ về trình duyệt để đẩy trực tiếp từng chữ của dàn ý (`plan_chunk`), nhật ký soạn (`agent_event`) và phần trăm tiến độ (`progress`). |
| **Hybrid OCR** | `DocumentProcessor`, `OCRService` | Cách đọc PDF tiết kiệm: trang nào đã có sẵn lớp chữ số hóa thì đọc nhanh bằng CPU (`PyMuPDF`), chỉ những trang scan dạng ảnh mới chuyển sang PNG gửi cho Vision LLM đọc chữ và công thức. |
| **Remotion & FFmpeg Fallback** | `apps/renderer`, `FFmpegVideoAssembler` | **Remotion** là dịch vụ chính dùng React + Chromium xuất video MP4 có hiệu ứng chuyển động và công thức KaTeX; **FFmpeg Fallback** là phương án dự phòng ghép ảnh PNG tĩnh với file WAV nếu Remotion đang tắt hoặc quá tải. |
| **Scale-to-zero / Cold Start** | Runpod Serverless (`workers_min=0`) | Cơ chế tự tắt toàn bộ card GPU về trạng thái $0 chi phí khi không có người tạo bài; lần gọi đầu tiên sau khi nghỉ sẽ mất thêm khoảng 20–60 giây khởi động lại container (Cold Start). |
| **Chế độ giả lập (Mock Mode)** | `*_MOCK_MODE=true` trong `.env` | Chế độ trả về sẵn dàn ý mẫu, ảnh minh họa khung lưới và âm thanh WAV hợp lệ ngay trên CPU giúp lập trình viên chạy thử trọn bộ tính năng ở máy cá nhân mà không cần nối tới GPU thật. |
