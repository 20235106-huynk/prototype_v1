# 05. Luồng Đọc Tài Liệu, Chia Mục Lục & Soạn Bài Giảng

Khi dùng LLM để soạn bài giảng từ sách giáo trình, hai lỗi rất hay gặp là:
1. **Đứt đoạn ở tài liệu dài**: Cắt cứng vài chục nghìn ký tự đầu khiến AI bỏ quên toàn bộ các chương cuối.
2. **Tự bịa kiến thức**: AI chêm thêm số liệu, năm lịch sử hoặc công thức không hề có trong tài liệu của giáo viên.

Dưới đây là cách code trong `apps/api/app/domains/materials/` và `domains/lectures/` xử lý hai vấn đề này.

---

## 1. Đọc file đầu vào & tự động quét OCR khi cần

Toàn bộ bước đọc file nằm tại [domains/materials/parser.py](../apps/api/app/domains/materials/parser.py) và [domains/materials/ocr.py](../apps/api/app/domains/materials/ocr.py):

```mermaid
flowchart TD
    Upload["File người dùng tải lên (<= 25 MB)"] --> Check{"Loại file?"}

    Check -->|.txt / .md| Text["Đọc chuỗi UTF-8"]
    Check -->|.docx| Docx["python-docx: Đọc đoạn văn + kẻ bảng Markdown"]
    Check -->|.pptx| Pptx["python-pptx: Đọc chữ trên slide + bảng + ghi chú"]
    Check -->|.png / .jpg / .webp| OCR["OCRService: Gửi ảnh sang Vision LLM đọc thành Markdown + LaTeX"]
    Check -->|.pdf| PDF["PyMuPDF: Kiểm tra từng trang (tối đa OCR_MAX_PAGES)"]

    PDF -->|">= 50 ký tự (PDF có sẵn lớp chữ)"| FastPDF["Lấy chữ trực tiếp bằng CPU (không tốn GPU)"]
    PDF -->|"< 50 ký tự (Trang PDF scan)"| Img["Xuất trang đó ra ảnh PNG 150 DPI"] --> OCR

    Text --> Split["Tách thành các mục sec_01, sec_02... (<= 3000 ký tự/mục)"]
    Docx --> Split
    Pptx --> Split
    FastPDF --> Split
    OCR --> Split
```

- **Mẹo tiết kiệm GPU cho OCR**: Thay vì phải nuôi thêm một máy chủ GPU thứ 4 chuyên chạy OCR, mặc định `OCR_PROVIDER="vlm_openai"` gửi thẳng ảnh trang sách sang chính model `Qwen/Qwen4-35B-A3B` (vốn đọc được cả ảnh, chữ tiếng Việt lẫn công thức toán LaTeX). Khi nào lượng sách scan lên tới hàng nghìn trang mỗi ngày, bạn chỉ cần đổi biến môi trường sang `runpod_queue` để trỏ về worker MinerU/PaddleOCR riêng.

---

## 2. Đánh mã mục lục `sec_XX` thay vì cắt cụt văn bản

Sau khi có văn bản Markdown sạch, [domains/materials/indexer.py](../apps/api/app/domains/materials/indexer.py) lưu từng phần vào bảng `material_sections`:
- Mỗi mục được gán một mã ngắn gọn: `sec_01`, `sec_02`, `sec_03`... kèm số trang gốc (`Page 4`, `Slide 7`) và một đoạn tóm tắt ngắn 2 câu.
- Khi bắt đầu soạn bài, bước lên dàn ý đọc **Mục lục tóm tắt** của toàn bộ các `sec_XX` (chỉ tốn khoảng 1.000–2.000 token cho cả cuốn tài liệu dài) nên nắm được trọn vẹn đầu-cuối tài liệu mà không bỏ sót chương cuối.
- Tới lúc soạn chi tiết chương nào, hệ thống mới rút **nguyên văn** các mục `sec_XX` của chương đó (cộng thêm các mục liên quan tìm qua vector `pgvector` nếu bật `EMBEDDING_ENABLED=true`) đưa cho AI viết slide.

---

## 3. Gói môn học có sẵn & Tạo gói môn học riêng cùng LLM tự host

Mỗi môn học có cách dẫn dắt rất khác nhau (dạy Toán cần giải mẫu từng bước, dạy Lập trình cần chỉ vào từng dòng code, dạy Y dược cần đi từ ca bệnh lâm sàng). Hệ thống kết hợp **5 gói môn học dựng sẵn** với tính năng **tự tạo gói môn học mới bằng LLM tự host**:

### 3.1. Năm gói môn học cung cấp sẵn (`BUILTIN_SUBJECT_PACKS` tại [packs.py](../apps/api/app/domains/lectures/packs.py))

| Mã gói (`pack_id`) | Môn học | Cách tổ chức bài | Bố cục đặc trưng & Bảng màu mặc định |
| :--- | :--- | :--- | :--- |
| `general` | Tổng quát | Đi từ nhận biết khái niệm → giải thích → ví dụ vận dụng (Bloom) | `bullets`, `image_split`, `two_column` · `academic_dark` |
| `stem_math_physics` | Toán – Lý – Hóa – Kỹ thuật | Đặt vấn đề → công thức LaTeX → giải mẫu từng bước (5E) | `formula_walkthrough` (KaTeX) · `stem_blueprint` |
| `computer_science` | CNTT & Lập trình | Bài toán → sơ đồ kiến trúc → đọc hiểu đoạn code → đánh đổi kỹ thuật | `code_walkthrough` · `academic_dark` |
| `humanities_business` | Kinh tế – Xã hội – Quản trị | Bối cảnh → khung lý thuyết → phân tích nguyên nhân/hệ quả qua tình huống | `two_column` · `modern_light` |
| `languages` | Ngoại ngữ | Giới thiệu từ/cấu trúc → so sánh câu Đúng/Sai → hội thoại áp dụng (PPP) | `two_column`, `bullets` · `minimal_slate` |

### 3.2. Luồng người dùng tự tạo gói môn học mới với LLM tự host ([pack_assistant.py](../apps/api/app/domains/lectures/pack_assistant.py))

Giáo viên dạy một môn chuyên sâu (ví dụ *Dược lý lâm sàng*, *Lịch sử Việt Nam lớp 12*, *Kế toán kiểm toán*) không cần phải tự viết các quy tắc kỹ thuật phức tạp mà thao tác qua 2 bước ngay trên giao diện ([PackBuilderModal.tsx](../apps/web/src/features/subject-packs/PackBuilderModal.tsx)):

```mermaid
flowchart LR
    Input["Giáo viên nhập ngắn gọn:\n• Tên môn học\n• Đối tượng học\n• Mong muốn cách dạy"] --> DraftAPI["POST /api/v1/packs/generate-draft\n(Gọi LLM tự host Qwen4-35B-A3B)"]
    DraftAPI --> Review["AI trả về bản nháp SubjectPackDraft:\n• Khung phương pháp & Chuẩn đầu ra\n• Trình tự chia slide & Bố cục ưu tiên\n• Bảng màu gợi ý & Tiêu chí chống bịa nguồn"]
    Review --> Edit["Giáo viên xem lại, tinh chỉnh\nvà bấm Lưu (POST /api/v1/packs)"]
    Edit --> DB[("Bảng subject_packs\n(Gắn với user_id hoặc Admin mở công khai)")]
    DB --> Compose["LectureComposer tự nạp gói này\nkhi tạo bài giảng mới"]
```

- Khi tạo bài giảng, hàm `resolve_subject_pack(db, pack_id, user_id)` kiểm tra trong danh sách 5 gói mặc định trước; nếu không phải gói mặc định sẽ tự tải cấu hình `CustomSubjectPack` từ PostgreSQL theo `slug` (đảm bảo chỉ chủ sở hữu hoặc gói được Admin đánh dấu `is_public=true` mới được phép dùng).

---

## 4. Ba bước soạn và kiểm tra chéo (`domains/lectures/composer.py`)

Class `LectureComposer` trong [composer.py](../apps/api/app/domains/lectures/composer.py) chia việc soạn bài thành 3 vai trò nối tiếp nhau:

1. **Bước 1 — Lên dàn ý (`_plan_curriculum`)**:
   Đọc toàn bộ Mục lục tóm tắt và số lượng slide người dùng mong muốn (`target_slide_count`), vừa stream bản dàn ý Markdown về trình duyệt cho người dùng đọc trước, vừa chia bài học thành danh sách các phần kèm mã nguồn `[sec_XX]`.
2. **Bước 2 — Soạn slide từng phần (`_draft_chapter_slides`)**:
   Đọc nguyên văn các mục `sec_XX` của phần đang xét, soạn danh sách slide theo đúng mật độ chữ người dùng chọn (`concise`, `balanced`, `detailed`), tự động gắn dòng nguồn trang ở cuối slide và viết riêng lời thuyết minh tự nhiên cho TTS.
3. **Bước 3 — Kiểm tra chéo với văn bản gốc (`_review_chapter`)**:
   Dùng một lượt gọi LLM ở `temperature=0.0` đối chiếu bản nháp slide với nguyên văn tài liệu nguồn. Nếu phát hiện số liệu/công thức không có trong bài gốc hoặc điểm dưới ngưỡng `AGENT_MIN_APPROVAL_SCORE` (mặc định `8.0/10`), hệ thống gửi danh sách lỗi quay lại Bước 2 để viết lại phần đó (tối đa `AGENT_MAX_REVISION_LOOPS` vòng).

---

## 5. Khối thành phần theo môn (`SlideElement`) & Kho hình ảnh tái sử dụng

Sau khi có cấu trúc `SlideDeckSpec` đã qua kiểm duyệt:
- Các khối thành phần có chữ/công thức/sơ đồ của môn học (`preferred_elements` như khung định lý, bảng giải nghĩa công thức, hộp code tô sáng dòng, thẻ từ vựng IPA, bong bóng hội thoại...) được vẽ trực tiếp bằng React/SVG/KaTeX trong `<SlideCanvas />`.
- Với các slide cần hình minh họa vật thể/khái niệm (`image_prompt`), worker thực hiện cơ chế **"Tìm trước — Sinh sau"**: truy vấn kho `visual_elements` bằng `pgvector` theo môn học; nếu chưa có hình đạt ngưỡng tương đồng mới gọi Runpod `FLUX.1-schnell` (kèm `visual_style_prompt` của môn và tách nền PNG trong suốt cho sticker/nhân vật) rồi lưu lại lên R2/MinIO để dùng chung cho các bài giảng sau. Xem chi tiết tại [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md).
