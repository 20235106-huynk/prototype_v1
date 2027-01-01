# 04. Design System Theo Môn Học & Kho Visual Element Tái Sử Dụng

> **Trạng thái**: Đặc tả thiết kế mở rộng nối tiếp [`03-design-system-and-ui.md`](03-design-system-and-ui.md), tương ứng với các thẻ Trello `PR-DS-01` → `PR-DS-09` (Design System) và `PR-LIB-01` → `PR-LIB-07` (Kho Visual Element) trong [`10-implementation-tasks.md`](10-implementation-tasks.md).

Tài liệu này mô tả kiến trúc mở rộng giúp mỗi môn học có bản sắc trình bày riêng trên cả **Slide** lẫn **Video MP4**, đồng thời kết hợp **khối thành phần vẽ bằng React/Code** với **kho hình ảnh Element sinh bằng AI (`FLUX.2`) có lưu trữ tái sử dụng**.

---

## 1. Kiến trúc Design System 3 tầng (1 Core + N Subject Presets)

**Chống tràn khung** (`packages/design-system/src/components/fit-slide.ts`): cỡ chữ tính từ độ dài nội dung, không đo DOM, nên web và video giống nhau. Tiêu đề `52 → 44 → 38px` để gọn trong hai dòng; code trên 10 dòng và danh sách từ 6 ý dùng cỡ nhỏ hơn; còn chật thì thu nhỏ cả vùng nội dung. Không cắt chữ. Màn soạn nhắc giáo viên tách bớt ý khi, trên khung 1920, có chữ trong vùng nội dung (ý, thẻ, công thức) nhỏ hơn 21,75px, hoặc code nhỏ hơn 14px; lời nhắc xét cả bản chiếu lẫn bản video có phụ đề. Ngưỡng code thấp hơn vì code dài vốn bắt đầu ở 19px. Hai ngưỡng này là mức 75% của cỡ đang thiết kế, chưa phải chuẩn đọc được trong lớp học. Video bật phụ đề chừa 120px ở đáy mọi khung hình. Lúc AI soạn bài, slide có khối chuyên môn mà quá đầy được tách sang slide mới thay vì thu nhỏ chữ (`apps/api/app/domains/lectures/dense_slides.py`): độ đầy ước từ số khối, số bước và độ dài chữ; lời giải `step_derivation` được ngắt giữa các bước; công thức hoặc ý mà khối trên cùng slide đã ghi y hệt thì bỏ; hình, các ý và dòng ghi nhớ nằm ở slide cuối, tiêu đề có số thứ tự `(1/3)`. Phần nào giáo viên đã đặt số slide thì không tách.

Thay vì tách mỗi môn học thành một Design System độc lập hoàn toàn (dễ vỡ bố cục, khó bảo trì và không tương thích với các môn học do giáo viên tự tạo), hệ thống chia làm **3 tầng rõ ràng**:

```mermaid
flowchart TB
    subgraph L1["Tầng 1: Core Slide Foundation (Cố định cho mọi môn)"]
        Grid["Khung chuẩn 1920×1080 (tự co giãn 720p qua px())"]
        SafeZone["Vùng an toàn cho phụ đề Video & trích dẫn nguồn sec_XX"]
        TypeScale["Thang cỡ chữ & giới hạn số dòng chống tràn khung"]
    end

    subgraph L2["Tầng 2: Subject Visual & Motion Preset (Theo từng môn)"]
        Palette["Cặp bảng màu gợi ý (Bản Tối cho Video / Bản Sáng cho máy chiếu)"]
        Motif["Họa tiết nền mờ đặc trưng (Lưới tọa độ, chấm terminal, giấy học thuật...)"]
        Motion["Nhịp chuyển động trên Remotion + Phong cách vẽ ảnh AI (visual_style_prompt)"]
    end

    subgraph L3["Tầng 3: Thư viện Domain Elements (Lắp ghép theo ngữ cảnh bài giảng)"]
        CodeBlocks["Structural Elements (React / SVG / KaTeX)\nĐịnh lý, công thức, hộp code, sơ đồ luồng, thẻ từ vựng, trục thời gian"]
        AIVisuals["AI Visual Elements (AI vẽ + Tách nền PNG trong suốt)\nSticker khái niệm, mô hình khoa học không chữ, nhân vật hội thoại"]
    end

    L1 --> L2 --> L3
```

### Nguyên tắc tách bạch quan trọng
1. **Đổi nền Sáng/Tối không làm mất đặc trưng môn học**: Giáo viên dạy Toán mặc định dùng nền tối `stem_blueprint` khi xuất video, nhưng khi chiếu trên lớp nhiều ánh sáng vẫn đổi sang nền sáng `modern_light` mà **giữ nguyên** được Khung Định lý, Bảng giải nghĩa công thức và Bước biến đổi của môn Toán.
2. **Chữ và cấu trúc vẽ bằng Code — Hình họa không chữ vẽ bằng AI**:
   - Mọi thành phần chứa chữ tiếng Việt, ký hiệu Toán hoặc sơ đồ mũi tên có nhãn đều dựng bằng **React / SVG / KaTeX** trong [`packages/design-system`](../packages/design-system) để sắc nét tuyệt đối.
   - Hình khoa học cần đúng số liệu (đồ thị, hình học, sơ đồ lực, mạch điện, phân tử) do **TikZ** vẽ từ thông số, xem mục 6.
   - Model sinh ảnh (gọi qua API) chuyên trách sinh **hình minh họa vật thể/khái niệm không chứa chữ (`text-free`)**, chỉ khi giáo viên bấm tạo, và được tách nền PNG trong suốt để ghép đẹp lên mọi bảng màu.

---

## 2. Danh mục Element mẫu theo từng nhóm môn học

Mỗi tờ slide (`SlideSpec`) giữ nguyên một trong 8 bố cục nền (`layout`), đồng thời có thể chứa mảng `elements?: SlideElement[]` để hiển thị các khối sư phạm chuyên sâu. Mỗi gói trong **7 gói môn học mặc định** (và gói tùy chỉnh `SubjectPack`) khai báo danh sách `preferred_elements` để LLM ưu tiên sử dụng:
- `stem_math_physics` dùng bộ khối STEM (mục 2.1) + hình vẽ TikZ (mục 6).
- `natural_sciences` (Sinh học – Địa lý – KHTN) kết hợp sơ đồ chu trình `flow_diagram`, thẻ số liệu `stat_cards`, bảng đối chiếu `cause_effect_matrix` và hình minh họa thực tế/kho hình (không bật `figure_kinds` Toán–Lý–Hóa).
- `computer_science` dùng bộ khối CNTT (mục 2.2).
- `literature_history` (Ngữ văn – Lịch sử) và `humanities_business` (Kinh tế – Xã hội – Pháp luật – Quản trị) dùng chung bộ khối trích dẫn văn bản, trục thời gian, nhân – quả và số liệu (mục 2.3).
- `languages` dùng bộ khối Ngoại ngữ (mục 2.4).

**Tên trường** của từng khối nằm ở [`types/elements.ts`](../packages/design-system/src/types/elements.ts); bản Python dùng đúng các tên đó. Ba bố cục `title`, `two_column`, `visual_focus` không vẽ khối trong `elements` (và cũng không tính chúng vào lời đọc hay hash video). Khi AI soạn, slide `title` có ý, cột, công thức, code hoặc khối thì máy chủ tự đổi sang `bullets` (chỉ có cột thì sang `two_column`) để không mất nội dung.

**Quy ước công thức trong các khối:**

| Loại trường | Gồm | Cách ghi |
| :--- | :--- | :--- |
| Chỉ có công thức | `formula_latex`, `formula_legend` (`items[].symbol`), `steps[].expression` khi `is_latex` là `true` | LaTeX thuần, không có dấu `$`: `F = ma`, `\vec{F}` |
| Câu chữ có thể xen công thức | `theorem_box` (`hypothesis`, `conclusion`), `formula_legend` (`items[].meaning`), `step_derivation` (`note`, và `expression` khi không đặt `is_latex`), `pitfall_alert` (`mistake`, `fix`), `objective_list` (`items[].text`), `key_takeaways` (`items`), `mini_quiz` (`question`, `options`, `explanation`) | Công thức đặt giữa `$...$`, dấu đô la thật viết `\$`: `Khi $a = 0$ thì vật đứng yên hoặc chuyển động thẳng đều`. Dấu `$` mở không đứng trước khoảng trắng; dấu `$` đóng không đứng sau khoảng trắng và không đứng ngay trước chữ số; cặp rỗng (`$$`) hoặc thiếu dấu đóng giữ nguyên chữ |
| Chữ thường của slide, có thể xen công thức | `title`, `subtitle`, `bullets`, `left_column`, `right_column`, `callout` | Như hàng trên. Web, video và HTML vẽ bằng KaTeX; PowerPoint và PNG đổi thành chữ đọc được (`x²`, `1/2`) |
| Còn lại | code, phiên âm, đơn vị, số liệu, ngày tháng và mọi trường khác | Chữ thường, không đọc `$`: `m/s^2`, `$5` |

### 2.1. Toán – Lý – Hóa – Kỹ thuật (`stem_math_physics`)
- **Họa tiết nền & Font**: Lưới tọa độ kỹ thuật mờ (`blueprint_grid`), font chữ không chân kết hợp **KaTeX** và `JetBrains Mono` cho đơn vị đo.
- **Các Element đặc trưng**:
  1. `theorem_box` *(Khung Định lý / Định luật)*: Header gắn nhãn màu (`Định lý`, `Định nghĩa`, `Hệ quả`), tách rõ hai phần **Giả thiết** và **Kết luận**.
  2. `formula_legend` *(Giải phẫu công thức)*: Khung công thức KaTeX đặt nổi bật phía trên + lưới thẻ giải thích ý nghĩa và **đơn vị chuẩn SI** của từng đại lượng bên dưới (ví dụ: ký hiệu `symbol = "F"`, nghĩa `Lực tác dụng`, đơn vị `unit = "N"`). *Trên video: làm sáng lần lượt từng đại lượng khớp với lời giảng.*
  3. `step_derivation` *(Biến đổi / Giải mẫu từng bước)*: Chuỗi `Bước 1 → Bước 2 → Bước 3` kèm ghi chú phép biến đổi ngắn ở mũi tên. *Trên video: xuất hiện tuần tự từng bước để người học kịp theo dõi.*
  4. `pitfall_alert` *(Cảnh báo lỗi thường gặp)*: Hộp cảnh báo màu hổ phách/đỏ nhấn mạnh lỗi sai dấu, quên đổi đơn vị hoặc thiếu điều kiện xác định.

### 2.2. CNTT & Lập trình (`computer_science`)
- **Họa tiết nền & Font**: Lưới chấm mờ (`terminal_dots`), khung cửa sổ kiểu trình soạn code với `JetBrains Mono`.
- **Các Element đặc trưng**:
  1. `code_spotlight` *(Khung mã nguồn có tô sáng dòng trọng tâm)*: Nâng cấp từ `code_block` với cột đánh số dòng, thanh tiêu đề tên file/ngôn ngữ và mảng `highlight_lines`. *Trên video: làm mờ nhẹ các dòng phụ, giữ sáng rõ cụm dòng đang phân tích.*
  2. `io_trace` *(Hộp Input → Output / Chạy thử)*: Cặp thẻ dữ liệu đầu vào và kết quả đầu ra đặt cạnh hoặc ngay dưới khung code.
  3. `flow_diagram` *(Sơ đồ khối kiến trúc 3–5 nút)*: Vẽ trực tiếp các nút và mũi tên có nhãn (`Client → API → Queue → Worker`) bằng React/SVG thay vì nhờ AI vẽ ảnh dễ sai chữ.
  4. `complexity_chips` *(Nhãn độ phức tạp & Đánh đổi)*: Cụm huy hiệu `Time: O(n log n)`, `Space: O(n)` đi kèm thẻ đối chiếu *Ưu điểm vs Đánh đổi (Trade-offs)*.

### 2.3. Kinh tế – Xã hội – Pháp luật – Quản trị (`humanities_business`)
- **Họa tiết nền & Font**: Nền phẳng trang nhã hoặc đường kẻ mảnh kiểu tạp chí học thuật (`editorial_lines`).
- **Các Element đặc trưng**:
  1. `stat_cards` *(Cụm 2–3 thẻ số liệu / mốc nổi bật)*: Con số hoặc mốc quan trọng cỡ lớn (`+18.5%`, `Năm 1986`, `Điều 14`) kèm dòng mô tả ngắn và mã trích nguồn.
  2. `timeline_strip` *(Trục thời gian / Chuỗi giai đoạn)*: Các mốc sự kiện lịch sử, chu kỳ kinh tế hoặc quy trình quản trị nối tiếp nhau. *Trên video: đường tiến trình sáng dần qua từng mốc.*
  3. `cause_effect_matrix` *(Khung Nhân – Quả / Đối chiếu góc nhìn)*: Hai vế đặt đối xứng có mũi tên nhân quả (`Nguyên nhân ➔ Hệ quả`) hoặc nhãn đối lập (`Góc nhìn A vs Góc nhìn B`).
  4. `source_quote` *(Khung trích dẫn nguyên văn / Điều khoản)*: Hộp trích dẫn có dấu ngoặc kép lớn và nhãn mục nguồn `sec_XX` ở chân hộp.

### 2.4. Ngoại ngữ (`languages`)
- **Họa tiết nền & Font**: Không gian thoáng (`clean_cards`), khoảng cách dòng rộng giúp dễ đọc song ngữ và phiên âm IPA.
- **Các Element đặc trưng**:
  1. `vocab_card` *(Thẻ từ vựng chuẩn)*: Từ mục tiêu + từ loại (`n`, `v`, `adj`) + phiên âm `/IPA/` + nghĩa tiếng Việt + câu ví dụ có in đậm từ khóa.
  2. `grammar_pattern` *(Thanh công thức cấu trúc câu)*: Ghép các khối màu theo vai trò ngữ pháp: `[Chủ ngữ]` + `[have / has + V3]` + `[since + mốc thời gian]`.
  3. `dialogue_bubbles` *(Hội thoại phân vai A – B)*: Bong bóng lời thoại 2 nhân vật kèm hình đại diện nhỏ để minh họa ngữ cảnh giao tiếp. *Trên video: từng lượt thoại hiện lên theo nhịp đọc.*
  4. `error_correction_pair` *(Cặp đối chiếu Sai ✗ → Đúng ✓)*: Đặt câu sai phổ biến (gạch ngang phần lỗi màu đỏ) sát cạnh câu tự nhiên (tô xanh phần sửa đúng).

### 2.5. Nhóm sư phạm dùng chung cho mọi môn (`general` & `CustomSubjectPack`)
1. `objective_list` *(Danh sách mục tiêu bài học đầu bài gắn bậc Bloom)*.
2. `key_takeaways` *(Thẻ tóm tắt ghi nhớ cuối chương có dấu tích `✓`)*.
3. `mini_quiz` *(Câu hỏi tự kiểm tra nhanh 3–4 đáp án)*: *Trên video dừng nhịp ngắn rồi tự tô sáng đáp án đúng kèm giải thích 1 câu.*

---

## 3. Kho Visual Element Sinh Bằng AI & Lưu Tái Sử Dụng ("Tìm trước — Sinh sau")

### 3.1. Bài toán giải quyết
Nếu 100 giáo viên cùng soạn bài có khái niệm *"Cấu tạo ti thể"*, *"Tán sắc ánh sáng qua lăng kính"* hay *"Nhân vật hội thoại tại sân bay"*, việc gọi model vẽ lại 100 lần vừa tốn phí, vừa mất thời gian chờ, vừa thiếu đồng nhất.

Hệ thống biến model sinh ảnh thành **công cụ bồi đắp thư viện Visual Element**: lần đầu chưa có thì để khung chờ, khi giáo viên bấm tạo mới gọi API sinh ảnh chuẩn hóa rồi lưu lại; các bài giảng sau tìm thấy trong kho sẽ lấy ra dùng ngay trong vài mili-giây.

### 3.2. Luồng hoạt động chi tiết

```mermaid
flowchart TD
    Need["LLM soạn Slide cần hình minh họa\ncho khái niệm X (thuộc môn subject_pack)"] --> Embed["Tạo vector truy vấn (BAAI/bge-m3, 1024 chiều)\ntừ concept_key + mô tả ngắn"]
    Embed --> Search["Truy vấn bảng visual_elements bằng pgvector\n(lọc status != 'hidden', ưu tiên cùng subject_pack hoặc 'shared')"]

    Search -->|"Cosine Similarity >= 0.86\n(CACHE HIT)"| Reuse["Lấy ngay storage_key trên R2/MinIO\n• Không phải chờ vẽ\n• Tăng usage_count + 1"]

    Search -->|"Chưa có hình phù hợp\n(CACHE MISS)"| Wait["Để khung chờ hình + gợi ý\n(0 credit, không gọi model vẽ)"]
    Wait -->|"Giáo viên bấm Tạo bằng AI\n(2 credit)"| Style["Ghép prompt chuẩn:\nconcept_prompt + SubjectPack.visual_style_prompt\n+ 'no text, no labels, no watermark'"]
    Style --> Flux["Gọi API tạo hình:\n1. IMAGE_GEN_MODEL vẽ hình\n2. Nếu kind là sticker/character -> IMAGE_CUTOUT_MODEL tách nền PNG (RGBA)"]
    Flux --> Save["Upload PNG lên R2/MinIO (elements/{pack}/{uuid}.png)\n+ Lưu dòng mới vào bảng visual_elements kèm vector"]
    Save --> Done["Gắn image_url vào SlideSpec"]
    Reuse --> Done
```

### 3.3. Khóa phong cách vẽ theo môn (`visual_style_prompt`) & Tách nền PNG trong suốt
1. **Không chứa chữ trong ảnh AI**: Prompt gửi tới model vẽ luôn ép quy tắc không vẽ chữ/nhãn bên trong hình. Mọi nhãn chú thích tiếng Việt đều do React vẽ bên ngoài ảnh — nhờ đó 1 hình minh họa dùng lại được cho cả bài Tiếng Việt lẫn Tiếng Anh.
2. **Phong cách riêng theo môn (`visual_style_prompt` trên `SubjectPack`)**:
   - `stem_math_physics` & `natural_sciences`: *"clean scientific vector illustration, crisp edges, isolated object on solid plain background, high contrast, no text, no numbers"*
   - `computer_science`: *"minimalist isometric tech vector icon, clean geometric shapes, isolated subject on plain background, no text"*
   - `languages`: *"friendly modern textbook character illustration, expressive, flat vector style, isolated on plain background, no speech bubbles"*
   - `literature_history` & `humanities_business`: *"clean editorial infographic illustration, balanced warm academic palette, isolated subject, no text"*
3. **Tách nền PNG trong suốt (`RGBA`) bằng API**:
   - Với các hình loại `sticker`, `character` (chiếm đa số element gắn vào slide), `media/image_gen.py` gửi hình vừa vẽ sang `IMAGE_CUTOUT_MODEL` để tách nền. Ảnh trả về không có nền trong suốt thì báo lỗi.
   - Nhờ nền trong suốt, cùng một element *"Quả tim"* hay *"Lăng kính"* đặt lên slide nền Tối (`stem_blueprint`) hay đổi sang nền Sáng (`modern_light`) đều ăn khớp tự nhiên, không bị viền hộp chữ nhật khác màu.

---

## 4. Thiết kế Dữ liệu & Schema Mở Rộng

### 4.1. Bảng mới `visual_elements` trong PostgreSQL

| Cột | Kiểu dữ liệu | Ý nghĩa |
| :--- | :--- | :--- |
| `id` | `UUID` (PK) | Khóa chính `UUID v4` |
| `subject_pack` | `String(64)` (Index) | Mã môn học (`stem_math_physics`, `slug` gói tự tạo, hoặc `"shared"` dùng chung) |
| `kind` | `Enum` | `sticker` (vật thể tách nền) · `character` (nhân vật) · `scene` (cảnh nền đầy đủ) · `motif` (họa tiết) |
| `concept_key` | `String(160)` (Index) | Khái niệm chuẩn hóa ngắn gọn (ví dụ: `"mitochondria"`, `"convex_lens"`) |
| `title` | `String(200)` | Tên hiển thị tiếng Việt trong thư viện Studio (ví dụ: `"Cấu tạo Ti thể"`) |
| `tags` | `JSONB` | Mảng từ khóa tìm kiếm nhanh `["sinh học", "tế bào", "ti thể"]` |
| `prompt_used` | `Text` | Câu lệnh prompt thực tế đã dùng để sinh ảnh |
| `storage_key` | `String(500)` | Đường dẫn file PNG trên MinIO / Cloudflare R2 |
| `width` / `height` | `Integer` | Kích thước ảnh gốc (pixel) |
| `has_alpha` | `Boolean` | `true` nếu đã tách nền trong suốt (`RGBA`) |
| `embedding` | `Vector(1024)` | Vector ngữ nghĩa (`BAAI/bge-m3`, gắn chỉ mục `HNSW`) để tìm kiếm Việt – Anh |
| `usage_count` | `Integer` | Số lần đã được tái sử dụng trong các bài giảng |
| `status` | `Enum` | `auto` (mới sinh tự động) · `verified` (Admin duyệt chuẩn) · `hidden` (ẩn hình xấu/lỗi) |
| `is_public` | `Boolean` | Mặc định `true` cho kho chung; có thể đặt `false` cho tài sản riêng của tổ chức |
| `created_by_id` | `UUID` (FK, nullable) | Người dùng đầu tiên kích hoạt tạo element này |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | Thời gian chuẩn UTC |

### 4.2. Các trường mở rộng trên `SubjectPack` & `SlideSpec`

- **Trên `SubjectPack` và bảng `subject_packs`**:
  - `preferred_elements`: `list[str]` — danh sách loại `SlideElement` ưu tiên của môn (ví dụ `["theorem_box", "formula_legend", "step_derivation"]`).
  - `visual_style_prompt`: `str` — hậu tố khóa phong cách mỹ thuật khi sinh element mới cho môn học đó (khi giáo viên dùng Trợ lý AI tạo môn mới qua `POST /packs/generate-draft`, LLM tự gợi ý luôn trường này, làm ở `PR-DS-09`).
  - `background_motif`: `"none" | "blueprint_grid" | "terminal_dots" | "editorial_lines" | "clean_cards"`.
- **Trên `SlideSpec` (`packages/design-system/src/types/slide.ts` & `apps/api/app/media/slide_spec.py`)**:
  - `elements?: SlideElement[]` — mảng các khối thành phần chuyên môn đặt trong vùng nội dung chính của slide (tương thích ngược 100%: nếu `elements` rỗng hoặc không truyền, `SlideCanvas` vẽ theo `bullets` / `left_column` / `formula_latex` như hiện tại).
  - Khối AI trả sai hoặc lạ thì máy chủ bỏ riêng khối đó (tối đa 6 khối một slide). Giáo viên gửi khối sai thì nhận `422`; web không gửi `elements` thì máy chủ giữ các khối đang có.
  - `visual_element_id?: string | null` — tham chiếu tới bản ghi `visual_elements.id` nếu hình trên slide lấy từ kho tái sử dụng.

---

## 5. Trải nghiệm trong Slide Studio & Chính sách Credit

1. **Khi hệ thống tự tạo bài giảng mới**:
   - Nếu tái sử dụng được element sẵn có trong kho (`CACHE HIT`): gắn ngay, **miễn phí**.
   - Nếu chưa có trong kho (`CACHE MISS`): slide để **khung chờ hình**, không gọi GPU và không thu credit. Giáo viên bấm **Tạo bằng AI** thì mới thu `COST_IMAGE_PER_SLIDE` (2 credits) và lưu hình vào kho chung.
2. **Trong màn hình chỉnh sửa `SlideStudio` (`apps/web`)**:
   - Giáo viên thao tác với khung hình minh họa trên slide qua các lựa chọn rõ ràng (và trong lúc chờ tạo hình, các slide khác vẫn sửa chữ bình thường):
     - **Thêm hình của tôi** *(0 credit)*: Tải hình tự tìm được hoặc ảnh riêng của lớp/trường lên. Hình này luôn riêng tư, không đưa vào kho chung.
     - **Chọn từ Thư viện Element của môn** *(0 credit, khi kho đã triển khai)*: Tìm kiếm theo từ khóa/môn học và thay ảnh tức thì trên khung xem trước 16:9.
     - **Tạo bằng AI** *(2 credits)*: Nhập mô tả mới + chọn kiểu (`Sticker tách nền` hoặc `Ảnh minh họa đầy đủ`), gọi AI vẽ mới và tự lưu bổ sung vào thư viện chung của môn (`is_public = true`, ẩn prompt và người tạo). Trước khi bấm tạo, giao diện nói rõ hình sẽ được chia sẻ vào kho chung để giáo viên chủ động không đưa nội dung riêng tư vào gợi ý.
     - **Gỡ hình** *(0 credit)*: Xóa hình hiện tại (kể cả hình trích nhầm từ tài liệu hoặc hình vẽ TikZ) để trả slide về khung chờ hình.
3. **Kiểm duyệt chất lượng nhanh qua `/admin`**:
   - Trong trang quản trị `SQLAdmin`, Admin có thể lọc danh sách `visual_elements` có `usage_count` cao để đánh dấu `verified` (ưu tiên cộng điểm khi tìm kiếm), hoặc đổi các hình AI vẽ chưa đẹp sang `hidden` để không bao giờ xuất hiện lại ở các bài giảng sau.

---

## 6. Hình khoa học vẽ bằng TikZ

Hình khoa học sai một góc hay một nhãn là dạy sai, mà model sinh ảnh thì không đảm bảo được điều đó. Vì vậy AI chỉ chọn **loại hình** và điền **thông số**; [SymPy](https://github.com/sympy/sympy) và công thức viết sẵn trong code lo phần tính toán, còn [TikZ](https://ctan.org/pkg/pgf) là công cụ vẽ duy nhất. Lý do chọn cách này ghi ở [ADR 006](decisions/006-tikz-science-figures.md).

### 6.1. Loại hình và gói LaTeX

| `kind` | Dùng cho | Thông số AI điền | Phần code tự tính | Gói |
| :--- | :--- | :--- | :--- | :--- |
| `function_graph` | Đồ thị hàm số | Biểu thức, khoảng x | Dãy điểm, cực trị, tiệm cận, chỗ đặt nhãn | TikZ |
| `variation_table` | Bảng biến thiên | Biểu thức | Nghiệm đạo hàm, dấu, giới hạn, chiều biến thiên | `tkz-tab` |
| `geometry_2d` | Hình học phẳng | Tọa độ và tên điểm, đường cần dựng | Chân đường cao, tâm và bán kính đường tròn | TikZ |
| `solid_geometry` | Hình chóp, lăng trụ, nón, trụ, cầu | Loại khối, tên đỉnh | Vị trí đỉnh, nét khuất theo mẫu từng khối | TikZ |
| `data_chart` | Biểu đồ cột, đường, quạt | Nhãn, dãy số, tên trục | Thang chia trục, tỷ lệ phần trăm | TikZ |
| `force_diagram` | Lực trên mặt ngang, mặt nghiêng, dây treo | Kiểu tình huống, góc, khối lượng, ma sát | Hướng và độ dài các lực, trượt hay đứng yên | TikZ |
| `lens_ray` | Tia sáng qua thấu kính mỏng | Loại thấu kính, tiêu cự, vị trí và chiều cao vật | Vị trí, chiều và độ lớn của ảnh | TikZ |
| `circuit` | Mạch nối tiếp, song song | Linh kiện, trị số, cách nối | Bố trí dây | CircuiTikZ |
| `molecule` | Công thức cấu tạo | Tên chất trong danh sách | — | `chemfig` |
| `periodic_table` | Bảng tuần hoàn | Nguyên tố cần tô nổi | — | TikZ |

PGF/TikZ và các gói trên là bộ gói lâu năm, dùng rộng rãi trong tài liệu học thuật và vẫn được cập nhật. Giấy phép là LPPL hoặc GPL. SymPy dùng giấy phép BSD.

LaTeX chạy bằng [Tectonic](https://github.com/tectonic-typesetting/tectonic): một file chương trình khoảng 26 MB, chỉ tải những gói thật sự dùng (khoảng 48 MB cho các hình đã thử). Không cần cài bản TeX Live đầy đủ, không cần thêm máy chủ hay GPU. PDF được đổi sang PNG bằng PyMuPDF đã có sẵn trong dự án.

Vẽ thử ngày 2026-12-22 tám hình: bảng biến thiên và đồ thị y = x³ − 3x + 1 (số liệu do SymPy tính), tam giác nội tiếp, hình chóp tứ giác, mặt nghiêng, thấu kính hội tụ, mạch có đèn, công tắc và đồng hồ đo, phân tử aspirin. Cả tám đúng nội dung, tiếng Việt đủ dấu, mỗi hình dưới 1 giây khi ngắt mạng. Chưa thử `data_chart`, `periodic_table` và các khối tròn.

**Hình nào khó vẽ thì không vẽ.** Tế bào, cơ quan, dụng cụ thí nghiệm, bản đồ và cảnh thực tế dùng luồng hình bình thường: hình trong tài liệu, kho hình, rồi khung chờ để giáo viên tải hình lên hoặc bấm **Tạo bằng AI** (2 credit). Gói Sinh học – Địa lý – KHTN (`natural_sciences`) vì thế để trống `figure_kinds`. Không thêm công cụ vẽ thứ hai cho những loại này.

### 6.2. Dữ liệu trên slide

`SlideSpec` có thêm trường `figure`, là union phân biệt bằng `kind`. Hình vẽ xong lưu ở `image_key` như mọi hình khác, với `image_source = "drawn"`.

```json
{
  "figure": {
    "kind": "force_diagram",
    "scene": "inclined_plane",
    "angle_degrees": 30,
    "mass_kg": 4,
    "friction": { "static": 0.4, "kinetic": 0.3 }
  }
}
```

Trong ví dụ này AI không ghi hướng của lực nào cả. Trọng lực, phản lực và lực ma sát do code suy ra.

Loại hình nào được dùng cho môn nào là dữ liệu: danh sách `figure_kinds` trong `standards_json` của gói môn học. Nhờ vậy giáo viên có gói riêng cũng bật được mà không phải sửa code.

### 6.3. Quy tắc

1. **AI hiểu bài, code tính toán.** AI chọn loại hình và lấy thông số từ tài liệu. Mọi giá trị suy ra được đều do code tính, để bảng biến thiên và đồ thị của cùng một hàm luôn khớp nhau, và để giáo viên sửa một số là cả hình đổi theo mà không gọi lại AI.
2. **AI không viết code LaTeX.** Mỗi `kind` có một file mẫu do dự án viết. Code chỉ điền vào mẫu các con số đã tính và nhãn đã thoát hết ký tự đặc biệt. Biểu thức hàm số được phân tích theo danh sách phép toán cho phép rồi mới dựng thành biểu thức SymPy; không dùng `eval` hay `sympify` trên chuỗi thô.
   - Quy tắc này là bắt buộc để an toàn: đã thử, chế độ `--untrusted` của Tectonic chặn chạy lệnh nhưng LaTeX **vẫn đọc được file trên máy** qua `\input`.
3. **Kiểm tra trước khi vẽ.** Góc ngoài khoảng, biểu thức lạ, quá nhiều điểm, tình huống vô lý, chất không có trong danh sách đều bị từ chối. Lúc soạn slide thì lùi về khung chờ, không làm hỏng lần chạy `slides`. Mỗi lần vẽ chạy ở tiến trình riêng trong thư mục tạm, không nhận biến môi trường của ứng dụng, có giới hạn thời gian.
4. **Đúng hình chưa chắc đúng bài.** Bước kiểm tra chéo so cả thông số trong `figure` với tài liệu nguồn.
5. **Một file cho mọi nơi.** Mỗi hình xuất một PNG đủ nét cho 1080p; web, video và PowerPoint dùng chung. Trong PowerPoint nó là ảnh, muốn đổi thông số thì sửa trên web.
6. **Hình nằm trên thẻ nền trắng.** Các gói vẽ mặc định dùng nét đen, nên nền trắng giúp hình đọc được trên cả slide sáng lẫn tối. Đổi bảng màu slide thì không phải vẽ lại.
7. **Chỉ vẽ lại khi cần.** Tên file là mã băm của thông số và phiên bản bộ vẽ.
8. **Thay hoặc gỡ hình thì bỏ thông số.** Giáo viên gỡ hình, tải hình khác hoặc tạo bằng AI thì `figure` được xóa, để lần sửa sau không vẽ đè. Sửa thông số `figure` sẽ đánh dấu lời đọc của slide đó cần xem lại trước khi cập nhật video.
9. **Phiên bản cố định, không tải lúc chạy.** Ảnh Docker ghim phiên bản Tectonic và bộ gói, vẽ sẵn mọi mẫu lúc build để nạp bộ nhớ đệm, rồi chạy với `--only-cached`. Nâng phiên bản thì phải so lại ảnh mẫu.
10. **Ký hiệu theo sách Việt Nam.** Trọng lực ghi *P*, ma sát ghi *Fms*, linh kiện điện theo ký hiệu IEC (điện trở hình chữ nhật), số thập phân dùng dấu phẩy, bảng tuần hoàn ghi tiếng Việt.
