# 05. Luồng Đọc Tài Liệu, Chia Mục Lục & Soạn Bài Giảng

Khi dùng LLM để soạn bài giảng từ sách giáo trình, hai lỗi rất hay gặp là:
1. **Đứt đoạn ở tài liệu dài**: Cắt cứng vài chục nghìn ký tự đầu khiến AI bỏ quên toàn bộ các chương cuối.
2. **Tự bịa kiến thức**: AI chêm thêm số liệu, năm lịch sử hoặc công thức không hề có trong tài liệu của giáo viên.

Dưới đây là cách code trong `apps/api/app/domains/materials/` và `domains/lectures/` xử lý hai vấn đề này. Thứ tự các bước từ phía giáo viên nằm ở [11-user-flow.md](11-user-flow.md).

---

## 1. Đọc file đầu vào & tự động quét OCR khi cần

Toàn bộ bước đọc file nằm tại [domains/materials/parser.py](../apps/api/app/domains/materials/parser.py) và [domains/materials/ocr.py](../apps/api/app/domains/materials/ocr.py):

```mermaid
flowchart TD
    Upload["File tải lên (<= 25 MB)\nhoặc bộ nhiều ảnh chụp trang sách (<= 30 ảnh)"] --> Check{"Loại file?"}

    Check -->|.txt / .md| Text["Đọc chuỗi UTF-8"]
    Check -->|.xlsx (chương trình dạy)| Xlsx["openpyxl: Đọc các sheet & hàng bảng"]
    Check -->|.docx| Docx["python-docx: Đọc đoạn văn + kẻ bảng Markdown"]
    Check -->|.pptx| Pptx["python-pptx: Đọc chữ trên slide + bảng + ghi chú"]
    Check -->|1 hoặc nhiều .png / .jpg / .webp| OCR["OCRService: Gom theo thứ tự trang, gửi ảnh sang model OCR đọc thành Markdown + LaTeX"]
    Check -->|.pdf| PDF["PyMuPDF: Kiểm tra từng trang (tối đa OCR_MAX_PAGES trong khoảng chọn)"]

    PDF -->|">= 50 ký tự & đọc đúng thứ tự"| FastPDF["Lấy chữ trực tiếp bằng CPU (không tốn GPU)"]
    PDF -->|"< 50 ký tự / vỡ font / trộn dòng 2 cột"| Img["Xuất trang đó ra ảnh PNG 150 DPI"] --> OCR

    Text --> Split["Tách thành các mục sec_01, sec_02... (<= 3000 ký tự/mục)"]
    Xlsx --> Split
    Docx --> Split
    Pptx --> Split
    FastPDF --> Split
    OCR --> Split
```

- **Model OCR**: khi chạy thật dùng `OCR_PROVIDER="vast"`, gửi từng trang tới PaddleOCR-VL trên máy GPU thuê ([ADR 010](decisions/010-paddleocr-vl-for-ocr.md)). Không bật máy GPU thì `vlm_openai` gửi ảnh sang chính `LLM_MODEL` (model phải đọc được ảnh). Model dừng giữa chừng hoặc job lỗi thì đọc lại trang đó một lần, vẫn lỗi thì cả lần đọc báo lỗi kèm số trang.

- **Trang đủ chữ nhưng vẫn OCR** (`PR-PIPE-01`): trang vỡ font hoặc trang hai cột **bị trộn dòng** (nhiều câu ở cột này bị dòng của cột kia chen ngang). Trang hai cột đọc đúng thứ tự, đề thi, giáo án GV/HS, song ngữ, bảng đọc từng ô thì không gửi. Trang loại này chỉ được gửi khi còn chỗ trong `OCR_MAX_PAGES`; trang scan được ưu tiên và đọc trước. Không vẽ được ảnh, OCR lỗi, trả rỗng, hoặc ngắn hơn nửa chữ gốc (trừ trang vỡ font) thì giữ chữ PyMuPDF đã đọc; sau lỗi OCR đầu tiên không gửi thêm trang loại này trong lần đọc đó. `OCR_MOCK_MODE=true` thì không gửi, để không mất chữ thật. Trang scan mà OCR lỗi thì cả lần đọc báo lỗi. Ngưỡng nhận diện nằm ở đầu `materials/parser.py`, mới là phỏng đoán, chưa thử trên sách thật.
- **Giới hạn cần báo cho giáo viên**: mỗi bài đọc tối đa `OCR_MAX_PAGES` trang (mặc định 30) **trong khoảng trang giáo viên chọn** (với bộ nhiều ảnh chụp trang sách, tối đa 30 ảnh được gộp thành một học liệu nhiều trang theo đúng thứ tự chọn). PDF dài hơn giới hạn thì lúc tải lên chỉ đếm trang, chờ giáo viên chọn khoảng. Bộ ảnh chụp được lưu thành một PDF ghép. Mục của PDF và ảnh được tách theo từng trang (riêng đường sidecar, mỗi mục mang cả khoảng đã gửi). Khoảng đọc thêm sau được nối vào cùng học liệu, mã `sec_XX` đã có không đổi; khi đọc khoảng trang mới nối tiếp hoặc giao nhau với khoảng cũ, bộ tách mục lấy tiêu đề mục cuối cùng của trang liền trước làm ngữ cảnh để đầu khoảng mới không bị mất tiêu đề cha, và mục lục luôn sắp theo số trang.
- **Hình trong tài liệu** (`PR-PIPE-10`): hình gốc trong PDF, DOCX, PPTX được lưu vào bảng `material_images` (PNG, cạnh dài tối đa 2000px, tối đa 60 hình mỗi tài liệu). Bỏ hình quá nhỏ hoặc quá dài, hình một màu, logo lặp từ 3 trang và trang scan; ảnh chụp trang sách không tách hình. Lúc soạn slide, AI được chọn hình của các mục nguồn (trong khoảng trang của bài, học liệu của chính chủ bài) theo id `img_N`, mỗi hình một lần trong bài và chỉ ở bố cục vẽ được hình (không phải `title`, `two_column`). Hình chọn được chép sang `lectures/{lecture_id}/visuals/` (`image_source = "material"`); chép lỗi hoặc không có hình hợp thì slide giữ khung chờ.
- **Chặn file bung ra chiếm hết RAM** (kiểm tra trước khi giải mã, trả `422` kèm lý do): ảnh chụp JPG tối đa 65 triệu điểm ảnh (điện thoại 50 MP và 64 MP vẫn dùng được), định dạng khác 40 triệu; trang PDF cần vẽ ra ảnh không được chứa hình trên 100 triệu điểm (40 triệu nếu PDF có hình nén JPEG 2000); DOCX, PPTX, XLSX sau giải nén tối đa 150 MB, riêng phần XML 30 MB, 1 triệu thẻ và 1 triệu thuộc tính, chỉ nhận XML mã hóa UTF-8 hoặc UTF-16; XLSX tối đa 5.000 hàng có chữ, 20.000 hàng kể cả hàng trống, 200 cột và 5 triệu ký tự. Hình nằm trong tài liệu quá 40 triệu điểm (kể cả mặt nạ trong suốt) thì chỉ bỏ hình, vẫn đọc chữ.
- **Đọc nền** (`PR-PIPE-02`): lần đọc có hơn 3 trang phải OCR được giao cho worker (`workers/materials.py`); dùng `vast` thì một trang cũng đọc nền, vì máy GPU có thể vừa bật, trạng thái nằm ở `indexing_status`. Trong lúc đó bài giảng chưa lên dàn ý hay soạn slide từ tài liệu được (`409 not_ready`). Mỗi trang OCR xong được ghi ngay vào `ocr_draft`, nên đọc lại sau khi lỗi, hoặc ARQ chạy lại job, không quét lại trang đó. Quá 20 phút thì báo lỗi; worker chết đột ngột thì `workers/reaper.py` đặt `failed` sau 25 phút. Đọc thêm trang bị lỗi không ảnh hưởng các trang đã đọc xong. Đọc nền chờ OCR của trang đã đủ chữ tối đa 300 giây thay vì 60, đủ cho GPU nạp model.
- **Giới hạn độ dài** (trả `422` trước khi gọi LLM): tài liệu tối đa 500 mục và 1,5 triệu ký tự mỗi lần đọc, khoảng 800 trang Word; chương trình dạy tối đa 50 chặng (300.000 ký tự). Đọc 10 chặng đầu của chương trình mà chưa thấy bài nào thì dừng.
- **File hỏng hoặc đặt mật khẩu** trả `422` kèm lý do; mục chữ dài hơn 3.000 ký tự luôn được chia nhỏ.

---

## 2. Đánh mã mục lục `sec_XX` thay vì cắt cụt văn bản

Sau khi có văn bản Markdown sạch, [domains/materials/indexer.py](../apps/api/app/domains/materials/indexer.py) lưu từng phần vào bảng `material_sections`:
- Mỗi mục được gán một mã ngắn gọn: `sec_01`, `sec_02`, `sec_03`... kèm số trang gốc (`Page 4`, `Slide 7`) và một đoạn tóm tắt ngắn 2 câu.
- Khi bắt đầu soạn bài, bước lên dàn ý đọc **Mục lục tóm tắt** của toàn bộ các `sec_XX` (chỉ tốn khoảng 1.000–2.000 token cho cả cuốn tài liệu dài) nên nắm được trọn vẹn phần tài liệu đã đọc mà không bỏ sót các mục cuối.
- Tới lúc soạn chi tiết chương nào, hệ thống mới rút **nguyên văn** các mục `sec_XX` của chương đó (cộng thêm các mục liên quan tìm qua vector `pgvector` nếu bật `EMBEDDING_ENABLED=true`) đưa cho AI viết slide.

---

## 3. Gói môn học có sẵn & Tạo gói môn học riêng cùng LLM tự host

Mỗi môn học có cách dẫn dắt rất khác nhau (dạy Toán cần giải mẫu từng bước, dạy Sinh–Địa cần mô tả cơ chế/bản đồ, dạy Ngữ văn–Lịch sử cần trích dẫn tư liệu gốc, dạy Lập trình cần chỉ vào từng dòng code). Hệ thống kết hợp **7 gói môn học dựng sẵn** với tính năng **tùy chỉnh hoặc tự tạo gói môn học mới**:

> Gói môn đang được chuyển thành module có code, cắm vào cổng của core: xem [quyết định 008](decisions/008-subject-pack-ports.md). Môn **Toán** (`math`) là gói mới đầu tiên (4 loại tiết, 3 tùy chọn, kiểm tra giải nghĩa ký hiệu và điều kiện xác định) và **Ngữ văn** (`literature`) là gói thứ hai (5 loại tiết, 3 tùy chọn, 2 khối slide riêng và kiểm tra trích dẫn nguyên văn qua thư mục dùng chung `lecture_packs/shared`); 7 gói cũ dưới đây vẫn dùng cho tới khi có gói mới thay.
>
> Mục 3.1 (code đã có đủ 7 gói) và 3.2 là phần đã có nền tảng trong code. Mục 3.3 là thiết kế mục tiêu.

### 3.1. Bảy gói môn học cung cấp sẵn (`BUILTIN_SUBJECT_PACKS` tại [packs.py](../apps/api/app/domains/lectures/packs.py))

| Mã gói (`pack_id`) | Môn học | Cách tổ chức bài | Bố cục đặc trưng & Bảng màu mặc định |
| :--- | :--- | :--- | :--- |
| `general` | Tổng quát | Đi từ nhận biết khái niệm → giải thích → ví dụ vận dụng (Bloom) | `bullets`, `image_split`, `two_column` · `academic_dark` |
| `stem_math_physics` | Toán – Lý – Hóa – Kỹ thuật | Đặt vấn đề → công thức LaTeX & hình vẽ TikZ → giải mẫu từng bước (5E) | `formula_walkthrough` (KaTeX), `image_split` · `stem_blueprint` |
| `natural_sciences` | Sinh học – Địa lý – KHTN | Hiện tượng tự nhiên → cấu tạo / cơ chế / phân bố → liên hệ thực tiễn (5E, không bật hình TikZ Toán–Lý–Hóa) | `visual_focus`, `image_split`, `two_column` · `modern_light` |
| `computer_science` | CNTT & Lập trình | Bài toán → sơ đồ kiến trúc → đọc hiểu đoạn code → đánh đổi kỹ thuật | `code_walkthrough`, `two_column` · `academic_dark` |
| `literature_history` | Ngữ văn – Lịch sử | Bối cảnh tác phẩm/sự kiện → trích dẫn tư liệu gốc → phân tích / diễn biến – ý nghĩa | `two_column`, `bullets`, `summary` · `minimal_slate` |
| `humanities_business` | Kinh tế – Xã hội – Pháp luật – Quản trị | Tình huống → khung lý thuyết / quy định → phân tích số liệu & nguyên nhân/hệ quả | `two_column`, `bullets` · `modern_light` |
| `languages` | Ngoại ngữ | Giới thiệu từ/cấu trúc → so sánh câu Đúng/Sai → hội thoại áp dụng (PPP) | `two_column`, `bullets` · `minimal_slate` |

### 3.2. Luồng người dùng tự tạo gói môn học mới với LLM tự host ([pack_assistant.py](../apps/api/app/domains/lectures/pack_assistant.py))

Giáo viên dạy một môn chuyên sâu (ví dụ *Dược lý lâm sàng*, *Lịch sử Việt Nam lớp 12*, *Kế toán kiểm toán*) không cần phải tự viết các quy tắc kỹ thuật phức tạp mà thao tác qua 2 bước ngay trên giao diện ([PackBuilderModal.tsx](../apps/web/src/features/subject-packs/PackBuilderModal.tsx)):

```mermaid
flowchart LR
    Input["Giáo viên nhập ngắn gọn:\n• Tên môn học\n• Đối tượng học\n• Mong muốn cách dạy"] --> DraftAPI["POST /api/v1/packs/generate-draft\n(Gọi LLM)"]
    DraftAPI --> Review["AI trả về bản nháp SubjectPackDraft:\n• Khung phương pháp & Chuẩn đầu ra\n• Trình tự chia slide & Bố cục ưu tiên\n• Bảng màu gợi ý & Tiêu chí chống bịa nguồn"]
    Review --> Edit["Giáo viên xem lại, tinh chỉnh\nvà bấm Lưu (POST /api/v1/packs)"]
    Edit --> DB[("Bảng subject_packs\n(Gắn với user_id; Admin công khai\ngói của giáo viên bằng một bản sao)")]
    DB --> Compose["LectureComposer tự nạp gói này\nkhi tạo bài giảng mới"]
```

- Khi tạo bài giảng, hàm `resolve_subject_pack(db, pack_id, user_id)` kiểm tra trong danh sách 7 gói mặc định trước; nếu không phải gói mặc định sẽ tự tải cấu hình `CustomSubjectPack` từ PostgreSQL theo `slug` (đảm bảo chỉ chủ sở hữu hoặc gói được Admin đánh dấu `is_public=true` mới được phép dùng).
- Admin công khai gói của giáo viên là công khai một **bản sao**. Gói gốc vẫn riêng tư; giáo viên sửa hay xóa nó không ảnh hưởng bản sao, và bài giảng đang dùng gói gốc vẫn dùng gói gốc. Admin làm việc này bằng nút **Công khai bản sao** ở trang chi tiết gói trong `/admin`, hoặc qua `PUT /packs/{slug}`.

### 3.3. Tiêu chuẩn đầu vào, đầu ra và chương trình dạy (`PR-FLOW-12`, `PR-FLOW-13`)

Khi soạn bài, hệ thống cần biết hai điều: môn này nên dạy thế nào, và lớp này cần học gì. Điều thứ nhất nằm ở gói môn học, điều thứ hai nằm ở chương trình dạy do giáo viên nạp. Cả hai đều là dữ liệu sửa được, không viết cứng trong code hay trong prompt.

| | Gói môn học (`subject_packs`) | Chương trình dạy (`curricula`) |
| :--- | :--- | :--- |
| Trả lời câu hỏi | Môn này dạy và trình bày thế nào? | Lớp này học bài gì, cần đạt gì? |
| Nguồn | Gói có sẵn, hoặc bản riêng của giáo viên | Giáo viên nạp file, dán chữ hoặc nhập tay |
| Nội dung | Khung tiết dạy, tiêu chuẩn đầu vào và đầu ra, bố cục | Chủ đề, bài, số tiết, yêu cầu cần đạt, trang nguồn |

Tiêu chuẩn của gói môn nằm trong `standards_json`, gồm bốn phần:
- `lesson_structure`: tiết dạy có những hoạt động nào, mỗi hoạt động chiếm bao nhiêu thời gian.
- `required_inputs`: tài liệu nên có gì. Thiếu thì báo ở bước 1, không chặn.
- `required_outputs`: bộ slide phải có gì. Kiểm tra sau khi soạn, thiếu thì báo cho giáo viên.
- `figure_kinds`: môn này được vẽ những loại hình khoa học nào. Để trống thì không vẽ.

Bảng dưới là tiêu chuẩn mặc định của 7 gói, cập nhật ngày 2026-12-22 và nạp từ file dữ liệu. Giáo viên muốn khác thì bấm "Tạo bản của tôi" từ gói có sẵn rồi sửa.

| Gói | Đầu vào nên có | Đầu ra phải có |
| :--- | :--- | :--- |
| `general` | Nội dung bài, khái niệm chính | Mục tiêu, kiến thức chính, câu hỏi củng cố, tóm tắt |
| `stem_math_physics` | Định nghĩa hoặc định lý, công thức, ví dụ có lời giải, bài tập | Điều kiện áp dụng, giải nghĩa ký hiệu và đơn vị, ít nhất một bài giải từng bước, bài tự luyện |
| `natural_sciences` | Khái niệm hoặc hiện tượng, sơ đồ/hình ảnh hoặc số liệu quan sát, câu hỏi vận dụng | Mô tả cấu tạo hoặc cơ chế/quá trình, phân tích mối liên hệ thực tế, câu hỏi củng cố, tóm tắt |
| `computer_science` | Đề bài, đoạn code hoặc thuật toán, dữ liệu vào/ra mẫu | Bài toán, giải thích code, một lần chạy thử, bài thực hành |
| `literature_history` | Văn bản/đoạn trích hoặc tư liệu sự kiện có mốc thời gian, câu hỏi tìm hiểu bài | Bối cảnh, trích dẫn dẫn chứng nguyên văn từ tài liệu, phân tích nội dung/ý nghĩa, câu hỏi suy ngẫm |
| `humanities_business` | Tình huống hoặc bối cảnh, tư liệu/quy định hoặc số liệu có nguồn, câu hỏi thảo luận | Khung khái niệm/quy định, phân tích tình huống có dẫn chứng, câu hỏi thảo luận, kết luận |
| `languages` | Từ vựng hoặc cấu trúc mục tiêu, bài đọc hoặc hội thoại mẫu | Từ hoặc cấu trúc kèm ví dụ, luyện tập có kiểm soát, hoạt động giao tiếp |

Khi soạn bài, hai nguồn này kết hợp như sau:
1. Khung tiết lấy từ chương trình của giáo viên nếu trong đó có ghi. Không có thì lấy từ gói môn học, rồi mới tới gói `general`. Chương trình được đọc lúc đề xuất dàn ý, theo quyền xem của chủ bài: đã xóa, bỏ duyệt hoặc người khác chuyển về riêng tư thì dùng khung của gói môn.
2. Yêu cầu cần đạt chỉ lấy từ chương trình đã duyệt hoặc do giáo viên nhập. AI được gắn từng yêu cầu vào các phần của dàn ý, nhưng không được tự đặt ra yêu cầu rồi ghi là của chương trình. Yêu cầu nào chưa phần nào phụ trách thì báo ở bước duyệt dàn ý.
3. Chương trình chỉ nói học sinh cần đạt gì, nó không phải nguồn kiến thức. Nội dung slide vẫn phải bám học liệu.
4. Có khi đầu ra cần bài tập mà tài liệu không có. AI được đề xuất câu hỏi dựa trên nội dung sẵn có, nhưng slide đó mang `needs_review` với lý do "Câu hỏi do AI đặt, không có trong tài liệu".
5. AI không được dẫn theo số slide ("xem slide 4"), vì số slide còn đổi sau khi đọc lại và tách slide. Vẫn còn câu như vậy mà tài liệu không có thì slide mang `needs_review`; máy không tự đoán số mới.
6. Chữ trong file chương trình là dữ liệu, không phải chỉ dẫn cho AI. Hệ thống chỉ nhận kết quả đúng cấu trúc bảng.

---

## 4. Bốn bước soạn và kiểm tra chéo (`domains/lectures/composer.py`)

Class `LectureComposer` trong [composer.py](../apps/api/app/domains/lectures/composer.py) chia việc soạn bài thành 4 vai trò. Theo luồng mục tiêu, **Bước 1 là một lần chạy riêng (`kind = outline`) và dừng lại chờ giáo viên duyệt**; Bước 2, 3 và 4 thuộc lần chạy `slides`. Trong code, `propose_outline` làm Bước 1, `write_slides` làm Bước 2, 3 và 4:

1. **Bước 1 — Lên dàn ý (`_plan_curriculum`)**:
   Đọc Mục lục tóm tắt trong khoảng trang của bài, khung tiết dạy của môn, lớp, thời lượng, mục tiêu, yêu cầu cần đạt và số slide giáo viên muốn nếu có (`target_slide_count`), rồi chia bài học thành danh sách các phần. Mỗi phần có tên, loại hoạt động (`activity`), mục tiêu, yêu cầu cần đạt được gắn, số phút và mã nguồn `[sec_XX]`. Kết quả AI được chỉnh lại bằng code (`outline_rules.py`: mã mục và yêu cầu cần đạt phải có thật, tổng phút đúng thời lượng). `slide_count` chỉ có khi giáo viên đặt trước số slide, bình thường để trống. Kết quả được lưu vào `outline_json` để giáo viên sửa và duyệt.
2. **Bước 2 — Soạn slide từng phần (`_draft_chapter_slides`)**:
   Đọc nguyên văn các mục `sec_XX` của phần đang xét, xây dần theo vòng lặp: mỗi lượt AI nhìn dàn ý cả bài và các slide đã có của phần, viết tiếp 1–3 slide, tới khi tự báo đã dạy đủ. Số slide là kết quả của nội dung, không định trước. Vòng lặp dừng khi đủ, khi một lượt không thêm được gì, hoặc khi chạm trần an toàn `MAX_DECK_SLIDES` (chia cho các phần theo số phút). Các phần được soạn song song, tối đa `AGENT_CHAPTER_BATCH_SIZE` phần cùng lúc. Slide theo đúng mật độ chữ người dùng chọn (`concise`, `balanced`, `detailed`), tự động gắn dòng nguồn trang ở cuối slide và viết ghi chú đứng lớp (`speaker_notes`). Lời đọc cho TTS được viết ở lần chạy `narration`, từ slide giáo viên đã duyệt.
3. **Bước 3 — Kiểm tra chéo với văn bản gốc (`_review_chapter`)**:
   Dùng một lượt gọi LLM ở `temperature=0.0` đối chiếu bản nháp slide với nguyên văn tài liệu nguồn, và xét phần đó đã dạy đủ chưa theo loại hoạt động (`ACTIVITY_NEEDS`: ví dụ phần kiến thức cần giải thích, ví dụ mẫu và câu hỏi kiểm tra cho từng yêu cầu cần đạt). Thiếu mà tài liệu có thì soạn thêm; tài liệu không có thì chỉ ghi vào nhật ký soạn, không bịa. Nếu phát hiện số liệu/công thức không có trong bài gốc hoặc điểm dưới ngưỡng `AGENT_MIN_APPROVAL_SCORE` (mặc định `8.0/10`), hệ thống gửi danh sách lỗi quay lại Bước 2 để thay hoặc chèn đúng slide cần sửa (đối chiếu tối đa `AGENT_MAX_REVISION_LOOPS` lần).
   Hết số vòng mà vẫn chưa đạt, **hoặc chính bước kiểm tra bị lỗi**, thì các slide của phần đó mang `grounding_status = needs_review` để giáo viên biết mà xem lại. Lỗi ở bước kiểm tra không làm phần đó bị soạn lại. Phần nào giáo viên đã đặt `slide_count` thì soạn đúng số đó (thừa thì cắt, vẫn thiếu thì đánh dấu `needs_review`). Phần giảng có nhiều slide hơn số phút thì nhật ký soạn cảnh báo có thể không kịp giờ; giữa các vòng giữ bản có điểm cao nhất.
4. **Bước 4 — Đọc lại cả bài và tinh chỉnh (`_polish_deck`)**:
   Các phần được soạn riêng nên chỉ khi đọc liền cả bài mới thấy ý trùng, thuật ngữ lệch, chỗ nối gượng hay phần tổng kết không khớp. AI đọc toàn bộ slide rồi trả danh sách chỗ cần sửa (thay, chèn, bỏ slide), không viết lại cả bài. Phần nào bị sửa thì đối chiếu lại với tài liệu; bản mới kém hơn thì giữ bản cũ. Lặp lại tới khi không còn gì để sửa, tối đa `AGENT_DECK_POLISH_LOOPS` lần (mặc định 2, `0` là tắt). Bước này không đổi hình đã chọn và không thêm bớt slide ở phần giáo viên đã đặt số slide. AI trả lời rỗng hoặc sai mẫu thì hỏi lại đúng một lần; vẫn lỗi thì dùng bộ slide đã soạn và ghi vào nhật ký soạn. Hình được gắn sau bước này.

---

## 5. Khối thành phần theo môn (`SlideElement`) & Kho hình ảnh tái sử dụng

Sau khi có cấu trúc `SlideDeckSpec` đã qua kiểm duyệt:
- Các khối thành phần có chữ/công thức/sơ đồ của môn học (`preferred_elements` như khung định lý, bảng giải nghĩa công thức, hộp code tô sáng dòng, thẻ từ vựng IPA, bong bóng hội thoại...) được vẽ trực tiếp bằng React/SVG/KaTeX trong `<SlideCanvas />`.
- Hình lấy từ tài liệu gốc (`material_images`) được ưu tiên trước.
- Tiếp theo, với gói môn có khai báo `figure_kinds`, AI điền thông số vào `figure` rồi code tính toán và vẽ bằng TikZ ([04, mục 6](04-subject-design-and-element-library.md)). Bước kiểm tra chéo đọc cả các thông số này.
- Sau đó là hình có sẵn trong kho `visual_elements`, tìm bằng `pgvector` theo môn học.
- Không nơi nào có thì lần chạy `slides` **không gọi model sinh ảnh**: slide giữ `image_prompt` và gợi ý bằng ngôn ngữ của bài (`image_hint`) để hiện khung chờ. Chỉ khi giáo viên bấm tạo, lần chạy `image` mới gọi API tạo hình (phần kèm `visual_style_prompt` của môn và tách nền PNG trong suốt cho sticker/nhân vật làm ở `PR-LIB-03`) rồi lưu lại lên R2/MinIO để dùng chung cho các bài giảng sau. Xem chi tiết tại [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md).
