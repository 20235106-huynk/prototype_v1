# Vòng 1: Cách dạy, thông tin phải lấy và đối chiếu 19 khối slide

## 1. Kiểm tra hiện trạng trong code
- **Gói gộp nhiều môn, không có loại tiết:** `apps/api/app/domains/lectures/packs.py:61-280` chỉ có 7 gói (Toán–Lý–Hóa–Kỹ thuật chung 1 gói; Ngữ văn–Lịch sử chung 1 gói). Mỗi gói chỉ có 1 `lesson_structure` cố định 4 loại hoạt động `opening | knowledge | practice | application` (`apps/api/app/domains/lectures/standards_check.py:37`, `standards/defaults.json:1-150`).
- **Năng lực không tới câu lệnh AI:** `competency_standards` (`packs.py:48`) chỉ lưu DB và trả ra API (`routes_packs.py:46`), hoàn toàn **không xuất hiện trong `composer.py`**.
- **Chưa có luật lấy thông tin:** `required_inputs` (`standards_check.py:106-127`) chỉ dò từ khóa và 3 tín hiệu thô (`formula`, `code`, `question`; dòng 120 bỏ qua `image`), không quy định lấy nguyên văn hay tóm tắt, cũng không quy định xử lý khi thiếu.
- **Khối slide chỉ gợi ý chung cho cả gói:** `preferred_elements` (`packs.py:55`, `composer.py:1384`) áp dụng đều cho mọi hoạt động, không phân biệt bắt buộc hay tùy chọn theo loại tiết.

**Lưu ý nguồn chương trình:** Năng lực đặc thù 5 môn (Thông tư 32/2018/TT-BGDĐT) và khung 4 hoạt động (Công văn 5512/BGDĐT-GDTrH) đã được đối chiếu nội dung qua tóm tắt tra cứu từ `thuvienphapluat.vn`, `luatvietnam.vn`, `phapluat.gov.vn`, nhưng **chưa mở trực tiếp được URL toàn văn PDF trên `moet.gov.vn`** (chưa có nguồn URL trực tiếp). Tỷ lệ `%` thời gian và danh sách loại tiết dưới đây là **đề xuất sư phạm phổ biến** vì Công văn 5512 chỉ quy định 4 hoạt động cốt lõi chứ không ấn định `%` cứng (chưa có nguồn văn bản quy định `%` cứng).

---

## 2. Cách dạy và thông tin phải lấy cho 5 môn (mỗi môn 2 loại tiết)

Quy ước xử lý khi tài liệu thiếu: **Để trống** (không tạo nội dung), **Hỏi GV** (nhắc giáo viên bổ sung trước hoặc trên slide), **AI soạn + gắn cờ** (AI soạn gợi ý và tự động đánh dấu `needs_review` như cơ chế `mark_ai_questions` ở `standards_check.py:216`).

### 2.1. Toán học
- **Năng lực đặc thù (TT 32/2018 — chưa có nguồn URL trực tiếp):** Tư duy và lập luận toán học; Mô hình hóa toán học; Giải quyết vấn đề toán học; Giao tiếp toán học; Sử dụng công cụ, phương tiện học toán.
- **Loại tiết 1 — Hình thành kiến thức mới:** Mở đầu/Đặt vấn đề (10%) → Khám phá & Định nghĩa/Định lý (45%) → Ví dụ mẫu & Luyện tập (30%) → Vận dụng thực tế (15%).
- **Loại tiết 2 — Luyện tập / Chữa dạng bài:** Nhắc lại kiến thức & điều kiện (15%) → Phân dạng & Giải mẫu (30%) → Luyện tập phân bậc (45%) → Chốt lỗi sai & Vận dụng (10%).

| Hoạt động | Thông tin phải lấy từ tài liệu | Cách lấy | Thiếu thì làm gì | Khối slide cần có |
| :--- | :--- | :--- | :--- | :--- |
| Mở đầu / Nhắc lại | Tình huống thực tế, câu hỏi dẫn, công thức cũ | Tóm tắt tình huống; nguyên văn công thức | AI soạn tình huống ngắn + gắn cờ | `objective_list`, `formula_legend` |
| Kiến thức mới | Định nghĩa, định lý, điều kiện áp dụng, công thức, ký hiệu/đơn vị, đồ thị/hình học | **Nguyên văn** định lý, điều kiện, công thức, thông số hình | **Hỏi GV** (cấm AI bịa định lý/công thức) | `theorem_box` (bắt buộc), `formula_legend`, hình `function_graph`/`geometry_2d` |
| Ví dụ & Luyện tập | Đề ví dụ, lời giải mẫu, bài tập tự luyện, lỗi sai hay gặp | **Nguyên văn** đề; tóm tắt bước giải giữ nguyên phép biến đổi | Thiếu bài tập: AI soạn + gắn cờ; thiếu giải mẫu: AI giải + gắn cờ | `step_derivation` (bắt buộc), `pitfall_alert`, `mini_quiz` |
| Vận dụng | Bài toán thực tiễn liên môn/đời sống | Nguyên văn đề hoặc tóm tắt ngắn | AI soạn 1 bài gợi mở + gắn cờ | `key_takeaways`, `mini_quiz` |
- **Lỗi AI thường gặp:** Quên điều kiện xác định (`x > 0`, `a ≠ 0`), nhầm dấu/đơn vị, nhảy bước biến đổi, tự chế đề ra nghiệm lẻ hoặc vô nghiệm.

### 2.2. Hóa học *(cần tách khỏi gói Toán–Lý)*
- **Năng lực đặc thù (TT 32/2018 — chưa có nguồn URL trực tiếp):** Nhận thức hóa học; Tìm hiểu thế giới tự nhiên dưới góc độ hóa học; Vận dụng kiến thức, kĩ năng đã học.
- **Loại tiết 1 — Lý thuyết chất / Phản ứng:** Hiện tượng mở đầu (10%) → Cấu tạo, tính chất vật lý & hóa học (45%) → Phương trình & Bài tập (30%) → Ứng dụng & An toàn (15%).
- **Loại tiết 2 — Thực hành thí nghiệm:** Mục tiêu & An toàn hóa chất (15%) → Dụng cụ, hóa chất & quy trình (30%) → Hiện tượng & Giải thích/PTHH (40%) → Kết luận & Báo cáo (15%).

| Hoạt động | Thông tin phải lấy từ tài liệu | Cách lấy | Thiếu thì làm gì | Khối slide cần có |
| :--- | :--- | :--- | :--- | :--- |
| Mở đầu / An toàn | Hiện tượng đời sống; cảnh báo độc hại, cháy nổ, bảo hộ | Tóm tắt hiện tượng; **nguyên văn** cảnh báo an toàn | Thiếu cảnh báo an toàn: **Hỏi GV** (cấm tự chế quy trình) | `objective_list`, `pitfall_alert` |
| Cấu tạo / Quy trình TN | Tên IUPAC, công thức cấu tạo, dụng cụ, hóa chất, các bước tiến hành, hằng số | **Nguyên văn** tên chất, công thức, nồng độ, bước thí nghiệm | Thiếu quy trình/nồng độ: **Để trống & Hỏi GV** | `flow_diagram`, hình `molecule`/`periodic_table`, *(thiếu khối thí nghiệm)* |
| Tính chất / Hiện tượng | Phương trình hóa học, điều kiện (`t°`, xt, p), hiện tượng (màu, kết tủa `↓`, khí `↑`) | **Nguyên văn** PTHH và điều kiện; tóm tắt hiện tượng chính xác | Thiếu PTHH: **Hỏi GV**; thiếu giải thích ngắn: AI soạn + gắn cờ | `formula_legend`, `step_derivation`, *(thiếu khối PTHH)* |
| Luyện tập / Ứng dụng | Bài tập viết PTHH, tính toán mol, ứng dụng thực tế | Nguyên văn đề; tóm tắt ứng dụng | AI soạn câu hỏi củng cố + gắn cờ | `mini_quiz`, `key_takeaways` |
- **Lỗi AI thường gặp:** Cân bằng sai hệ số PTHH, bỏ quên điều kiện (`t°`, `H₂SO₄ đặc`), sai ký hiệu `↓`/`↑`, dùng lẫn danh pháp cũ với danh pháp IUPAC của CT 2018 (*sodium*, *acid*), bịa màu dung dịch hoặc quy trình thí nghiệm mất an toàn.

### 2.3. Ngữ văn *(cần tách khỏi gói Lịch sử)*
- **Năng lực đặc thù (TT 32/2018 — chưa có nguồn URL trực tiếp):** Năng lực ngôn ngữ (4 mạch Đọc, Viết, Nói và Nghe) và Năng lực văn học.
- **Loại tiết 1 — Đọc hiểu văn bản:** Khởi động & Tri thức ngữ văn/Bối cảnh (15%) → Đọc & Khám phá văn bản (50%) → Tổng kết nội dung–nghệ thuật (20%) → Kết nối đọc–viết (15%).
- **Loại tiết 2 — Thực hành Viết:** Yêu cầu kiểu bài & Phân tích ngữ liệu mẫu (25%) → Tìm ý & Lập dàn ý (30%) → Viết đoạn/bài (30%) → Bảng kiểm tự sửa & Chia sẻ (15%).

| Hoạt động | Thông tin phải lấy từ tài liệu | Cách lấy | Thiếu thì làm gì | Khối slide cần có |
| :--- | :--- | :--- | :--- | :--- |
| Khởi động / Kiểu bài | Tri thức ngữ văn, tác giả, xuất xứ, hoàn cảnh sáng tác, yêu cầu kiểu bài | **Nguyên văn** tên tác giả, năm, xuất xứ, khái niệm thể loại | Thiếu hoàn cảnh sáng tác: **Để trống** (không tự suy diễn) | `objective_list`, `theorem_box` *(định nghĩa thể loại)* |
| Đọc hiểu / Ngữ liệu mẫu | Đoạn trích thơ/văn tiêu biểu, câu hỏi tìm hiểu bài SGK, chi tiết nghệ thuật | **Bắt buộc nguyên văn** đoạn trích (giữ ngắt dòng thơ) và câu hỏi SGK | Thiếu đoạn trích gốc: **Để trống & Hỏi GV** (cấm AI bịa thơ/văn) | `source_quote` (bắt buộc), `cause_effect_matrix`, *(thiếu khối trích dẫn có chú giải)* |
| Lập dàn ý / Tổng kết | Bố cục kiểu bài, giá trị nội dung & nghệ thuật, dẫn chứng tiêu biểu | Tóm tắt luận điểm; **nguyên văn** dẫn chứng | Thiếu khung dàn ý mẫu: AI gợi ý khung chung + gắn cờ | `flow_diagram`, `key_takeaways` |
| Viết / Kết nối & Sửa | Đề bài viết ngắn, bảng kiểm tiêu chí đánh giá (rubric) | **Nguyên văn** đề và bảng kiểm nếu có | Thiếu bảng kiểm: AI gợi ý bảng kiểm + gắn cờ | *(thiếu khối bảng kiểm)*, `pitfall_alert` |
- **Lỗi AI thường gặp:** Bịa câu thơ hoặc trích sai chữ/sai ngắt dòng, nhầm năm sáng tác/tác giả, viết kiểu "văn mẫu" áp đặt cảm nhận thay vì đặt câu hỏi gợi mở, thiếu bảng kiểm đánh giá ở tiết Viết.

### 2.4. Lịch sử *(cần tách khỏi gói Ngữ văn)*
- **Năng lực đặc thù (TT 32/2018 — chưa có nguồn URL trực tiếp):** Tìm hiểu lịch sử; Nhận thức và tư duy lịch sử; Vận dụng kiến thức, kĩ năng đã học.
- **Loại tiết 1 — Bài học sự kiện / Quá trình:** Khởi động & Bối cảnh (10%) → Diễn biến theo thời gian–không gian (45%) → Nguyên nhân–Kết quả–Ý nghĩa (30%) → Vận dụng/Liên hệ (15%).
- **Loại tiết 2 — Thực hành khai thác sử liệu:** Nêu vấn đề lịch sử (10%) → Đọc & Đối chiếu nguồn sử liệu (45%) → Thảo luận & Nhận xét (30%) → Kết luận lịch sử (15%).

| Hoạt động | Thông tin phải lấy từ tài liệu | Cách lấy | Thiếu thì làm gì | Khối slide cần có |
| :--- | :--- | :--- | :--- | :--- |
| Mở đầu / Nêu vấn đề | Bối cảnh quốc tế/trong nước, câu hỏi nêu vấn đề | Tóm tắt bối cảnh bám sát SGK | AI viết 1 câu dẫn ngắn + gắn cờ | `objective_list`, `stat_cards` |
| Diễn biến / Sử liệu | Mốc ngày–tháng–năm, địa danh, nhân vật, số liệu, đoạn trích sử liệu + nguồn, lược đồ | **Nguyên văn** mốc thời gian, tên riêng, số liệu, sử liệu; tóm tắt diễn biến theo trục thời gian | Thiếu mốc năm/số liệu/sử liệu: **Để trống & Hỏi GV** (cấm bịa sử liệu) | `timeline_strip` (bắt buộc), `source_quote`, ảnh lược đồ gốc |
| Phân tích nhân–quả | Nguyên nhân, kết quả, ý nghĩa lịch sử, so sánh 2 giai đoạn/nhận định | Tóm tắt có dẫn chứng từ tài liệu | Không tự suy diễn ngoài tài liệu; thiếu nhận định thì **Để trống** | `cause_effect_matrix` (bắt buộc), `stat_cards` |
| Vận dụng / Kết luận | Bài học lịch sử, câu hỏi liên hệ hiện tại | Nguyên văn câu hỏi SGK | AI soạn 1 câu hỏi suy ngẫm + gắn cờ | `key_takeaways`, `mini_quiz` |
- **Lỗi AI thường gặp:** Sai ngày/tháng/năm sự kiện, nhầm tên nhân vật/địa danh, tự thêm nhận định lịch sử ngoài SGK, trình bày dàn trải không gắn với trục thời gian và không gian lược đồ.

### 2.5. Tiếng Anh
- **Năng lực đặc thù (TT 32/2018 — chưa có nguồn URL trực tiếp):** Năng lực giao tiếp bằng tiếng Anh qua 4 kỹ năng Nghe, Nói, Đọc, Viết theo Khung năng lực ngoại ngữ 6 bậc dùng cho Việt Nam.
- **Loại tiết 1 — Ngôn ngữ (Language: Vocabulary – Grammar):** Warm-up (10%) → Presentation từ vựng/ngữ âm/cấu trúc (35%) → Controlled Practice (35%) → Production giao tiếp ngắn (20%).
- **Loại tiết 2 — Kỹ năng (Skills: Reading / Speaking):** Pre-task dẫn nhập & từ khóa (15%) → While-task đọc/nghe tìm ý chính & chi tiết (45%) → Post-task thảo luận/đóng vai (30%) → Wrap-up (10%).

| Hoạt động | Thông tin phải lấy từ tài liệu | Cách lấy | Thiếu thì làm gì | Khối slide cần có |
| :--- | :--- | :--- | :--- | :--- |
| Warm-up / Pre-task | Chủ đề Unit, hình ảnh/câu hỏi dẫn, từ khóa trước khi đọc | Tóm tắt chủ đề; nguyên văn từ khóa | AI soạn 2 câu hỏi Warm-up đúng trình độ + gắn cờ | `objective_list`, `vocab_card` |
| Presentation / While-task | Từ mục tiêu, IPA, từ loại, cấu trúc ngữ pháp, bài đọc/hội thoại SGK, câu hỏi đọc hiểu | **Nguyên văn** danh sách từ, cấu trúc, bài đọc/hội thoại, câu hỏi SGK | Thiếu bài đọc nguồn: **Hỏi GV**; thiếu IPA/ví dụ đơn giản: AI bổ sung + gắn cờ | `vocab_card`, `grammar_pattern`, `dialogue_bubbles`, *(thiếu khối bài đọc)* |
| Controlled Practice | Bài tập chia động từ, điền từ, sửa lỗi, trắc nghiệm | **Nguyên văn** bài tập SGK | AI soạn thêm bài tập cùng trình độ + gắn cờ | `error_correction_pair`, `mini_quiz`, *(thiếu khối điền khuyết/nối)* |
| Production / Post-task | Tình huống đóng vai (role-play), gợi ý mẫu câu thảo luận cặp/nhóm | Nguyên văn nhiệm vụ SGK hoặc tóm tắt | AI gợi ý tình huống giao tiếp + gắn cờ | `dialogue_bubbles`, `key_takeaways` |
- **Lỗi AI thường gặp:** Sai phiên âm IPA hoặc trọng âm, dùng từ vựng/cấu trúc vượt trình độ lớp, dịch nghĩa tiếng Việt máy móc lệch ngữ cảnh, tạo câu hỏi Reading không khớp bài đọc gốc.

---

## 3. Đối chiếu 19 khối slide hiện có (`apps/api/app/media/slide_spec.py:345-363`)

| Nhóm khối hiện có (19 khối) | Mức độ đáp ứng cho 5 môn | Khoảng trống cần bổ sung (ưu tiên theo môn) |
| :--- | :--- | :--- |
| **Dùng chung (3):** `objective_list`, `key_takeaways`, `mini_quiz` | Đủ cho mục tiêu, tổng kết, trắc nghiệm 3–4 đáp án (`slide_spec.py:331`). | Thiếu **bảng kiểm / rubric** (`writing_checklist`) cho tiết Viết Ngữ văn và đánh giá sản phẩm thực hành. |
| **STEM (4) + 10 hình vẽ (`defaults.json:45-56`):** `theorem_box`, `formula_legend`, `step_derivation`, `pitfall_alert` | **Toán:** gần như đủ (tốt). **Hóa học:** thiếu rõ rệt cho phản ứng và thí nghiệm. | 1) **Hóa:** khối `chemical_equation` (PTHH có điều kiện trên mũi tên + hiện tượng) và khối `experiment_procedure` (dụng cụ, hóa chất, bước làm, hiện tượng, cảnh báo an toàn — `flow_diagram` bị giới hạn 3–5 nút ngắn ở `slide_spec.py:194`). 2) **Toán:** bài tập tự luyện phân bậc (không chỉ trắc nghiệm). |
| **CNTT (4):** `code_spotlight`, `io_trace`, `flow_diagram`, `complexity_chips` | Chỉ mượn được `flow_diagram` cho sơ đồ quá trình/cốt truyện. | Không cần thêm cho 5 môn này. |
| **XH & Lịch sử (4):** `stat_cards`, `timeline_strip`, `cause_effect_matrix`, `source_quote` | **Lịch sử:** đáp ứng tốt 80%. **Ngữ văn:** thiếu khối đọc hiểu văn bản có chú giải. | 1) **Ngữ văn:** khối `annotated_excerpt` (đoạn trích giữ ngắt dòng thơ + cột chú thích nghệ thuật song song; `source_quote` ở `slide_spec.py:263` chỉ là 1 chuỗi phẳng). 2) **Lịch sử:** lược đồ có chú thích điểm đánh số (tạm dùng hình gốc + `image_split`). |
| **Ngoại ngữ (4):** `vocab_card`, `grammar_pattern`, `dialogue_bubbles`, `error_correction_pair` | Đủ cho từ vựng, ngữ pháp, hội thoại, sửa lỗi. | **Tiếng Anh:** khối `fill_in_blank` (điền từ/chia động từ) và `reading_passage` (đoạn đọc ngắn có đánh dấu từ khóa/câu dẫn chứng). |

---

## 4. Kết luận chính cho cấu trúc gói môn mới
1. **Phải tách gói theo môn đơn và mở rộng khái niệm "loại tiết":** Gộp Toán–Hóa hay Văn–Sử làm hỏng hoàn toàn luật lấy thông tin (Hóa cần quy trình an toàn & PTHH, Văn cần đoạn trích nguyên văn & bảng kiểm viết, Sử cần mốc thời gian & sử liệu).
2. **Mỗi hoạt động trong loại tiết phải mang luật lấy thông tin 3 chiều:** `(thông tin cần lấy, nguyên văn/tóm tắt, khi thiếu: để trống / hỏi GV / AI soạn gắn cờ)` và truyền thẳng `competency_standards` + luật này vào `composer.py` thay vì chỉ dò từ khóa ở `standards_check.py`.
3. **19 khối hiện có phủ tốt Toán (gần đủ) và Lịch sử (80%), nhưng thiếu khối cốt lõi ở 3 môn:** Hóa học (`chemical_equation`, `experiment_procedure`), Ngữ văn (`annotated_excerpt`, `writing_checklist`), Tiếng Anh (`fill_in_blank`, `reading_passage`).
# Vòng 3: Cấu trúc gói môn cho cả ba nơi tác động (AI, Giao diện, Máy chủ)

## 1. Phản biện "Ý kiến của điều phối viên" (`3-bo-sung.md`)

1. **Bác bỏ kiểu ô `chọn nhiều` (multi-select) trong bộ hiển thị chung:** Ở 1366×768 (`phac-hoa-3.html:32`), cột phải chỉ cao 707px và mỗi dòng nhập được nén 38–54px. Nhóm checkbox nhiều lựa chọn dễ tràn dòng và phá vỡ khung vừa màn hình. Thực tế các tùy chọn môn học (thể loại văn, kỹ năng tiếng Anh, làm thí nghiệm, số bài tập) chỉ cần đúng **3 kiểu**: `select` (chọn một), `boolean` (bật/tắt), `number` (số).
2. **Bác bỏ việc luôn hiện cả 3 tùy chọn riêng trên mọi loại tiết:** Cột phải `phac-hoa-3.html:35-42` đã có sẵn 6 hàng; thêm 3 ô luôn hiện sẽ gây cuộn dọc trên laptop 1366×768. Đề xuất: giữ trần **tối đa 3 tùy chọn/môn**, nhưng thêm `when_lesson_types` (chỉ hiện ở loại tiết liên quan) và đưa ô **"Số bài tập"** đang viết cứng ở `phac-hoa-3.html:41` thành 1 `option` của gói Toán/Lý/Hóa → không tăng thêm hàng nào trên 1366×768.
3. **Bổ sung cho ý "tên feature lạ thì từ chối":** Chỉ từ chối `422` khi tạo/sửa gói (`POST/PUT /packs`). Khi **đọc lại gói cũ** mà một feature đã bị gỡ khỏi code trong tương lai, phải log cảnh báo và bỏ qua thay vì làm sập bài cũ.

## 2. Cấu trúc khai báo `options` và `features` trong gói v2

- **`options[]` (Tác động giao diện + AI + máy chủ):** Mỗi mục gồm:
  - `id`, `label`, `type` (`"select" | "boolean" | "number"`), `default`, `when_lesson_types` (tùy chọn).
  - Ràng buộc: `choices: [{value, label, prompt_hint?}]` cho `select`; `min`/`max`/`placeholder` cho `number`.
  - `effects` *(bắt buộc có ít nhất 1, không đổi gì thì bị `422` lúc kiểm tra gói)*: `prompt_template` (chèn vào prompt khi có giá trị), `enable_elements` / `disable_elements`, `toggle_features` (bật/tắt feature theo giá trị option).
- **`features[]` (Tác động logic máy chủ):** Mỗi mục gồm `id` (tên đăng ký trong Python), `stage` (`"pre_outline" | "post_chapter" | "post_deck"`), `enabled_by_default` (`bool`), `params` (`dict`, kiểm tra bằng Pydantic model riêng của từng feature).

## 3. Lưu trữ, kiểm tra API và bộ hiển thị chung trên Web

- **DB (`apps/api/app/domains/lectures/models.py:130-142`):** Thêm trên bảng `lectures`: `lesson_type_id` (`String(64)`, nullable), `activity_minutes` (`JSONB`, nullable), `ability_level` (`String(24)`, default `"standard"`), `pack_options` (`JSONB`, default `{}`). Bài cũ chưa có các cột này dùng mặc định loại tiết đầu tiên và `default` của gói, không hỏng khi mở/sửa.
- **Kiểm tra API (`routes_lecture.py:78,173` & `routes_packs.py:98,171`):**
  - `POST/PATCH /lectures`: chỉ validate những key mới gửi lên trong `pack_options` theo `pack.options` hiện hành (đúng kiểu, `select` ∈ `choices`, `number` trong `[min, max]`). Key cũ đã lưu trong DB nhưng bị xóa khỏi gói sau này được giữ nguyên khi đọc và không gây `422`. Khi đổi `subject_pack` (`routes_lecture.py:242`), tự reset `pack_options` về mặc định gói mới trừ khi client gửi kèm.
  - `POST/PUT /packs`: kiểm tra mọi `feature.id ∈ FEATURE_REGISTRY`, `feature.params` hợp lệ với schema của feature đó, và mọi `option` đều có `effects` không rỗng; sai trả `422`.
- **Bộ hiển thị chung trên Web (`apps/web/src/features/create-lecture/PackOptionsFields.tsx`):**
  - Không viết màn hình riêng cho từng môn. Nhận `pack.options`, `lessonTypeId`, `values`, `onChange`; lọc theo `when_lesson_types`.
  - Vẽ theo 3 kiểu chuẩn của `phac-hoa-3.html`: `select` ≤4 mục → thanh nút `.doan` (`aria-pressed`), >4 mục → `<Select>`; `boolean` → 2 nút `Có / Không` kiểu `.doan`; `number` → `<Input type="number">`. Đặt trong 1 hàng `grid-cols-1 sm:grid-cols-3` ở cuối nhóm "Kế hoạch dạy".

## 4. Sổ đăng ký hàm Python, điểm gắn `composer.py`, `source_hash` và phí

- **Sổ đăng ký (`apps/api/app/domains/lectures/pack_features.py`):** Dùng decorator `@register_feature(id, stage, params_model, extra_credits=0)` lưu vào `FEATURE_REGISTRY`. Gói chỉ gọi bằng tên + `params`, không chứa code. Các feature đợt đầu (thuần CPU, bounded timeout):
  - `sympy_verify_steps` (`post_chapter`): dùng SymPy (đã cài sẵn cho `figures/drawing.py`) kiểm tra tương đương đại số giữa các bước trong `step_derivation`; lệch → thêm vào `grounding_issues` và bật `needs_review`.
  - `verify_verbatim_quotes` (`post_chapter`): so sánh chuẩn hóa NFC đoạn trích trong `source_quote`/`annotated_excerpt` với `SectionSource.text` (tương tự `mark_ai_questions` ở `standards_check.py:216`); lệch nguyên văn → gắn `needs_review`.
  - `verify_chem_balance` (`post_chapter`): đếm nguyên tử hai vế PTHH bằng regex Python.
  - `verify_code_syntax` (`post_chapter`): dùng `ast.parse` kiểm tra cú pháp cho `code_block`/`code_spotlight` ngôn ngữ Python.
  - `check_exercise_quota` (`post_deck`): kiểm tra số bài tập tạo ra khớp `pack_options["exercise_count"]`, ghi cảnh báo vào `agent_trace` nếu thiếu.
- **3 điểm gắn vào `apps/api/app/domains/lectures/composer.py`:**
  1. **`pre_outline`:** Ngay sau `composer.py:305` (đã có `lesson_sections` và `document_map`, trước `_plan_curriculum` dòng `326`) → chạy feature kiểm tra/trích xuất nhẹ bằng code, trả `extra_context` nối vào prompt dàn ý và ghi `trace`.
  2. **`post_chapter`:** Trong `_finish_chapter` ngay sau `mark_ai_questions(result, source.text)` tại `composer.py:1002` (trước `attach_images` dòng `1004`; chạy sau `_polish_deck` dòng `445` nên kiểm tra luôn bản cuối) → kiểm tra từng slide và gắn `needs_review` + `grounding_issues` nếu lệch.
  3. **`post_deck`:** Trong `write_slides` ngay sau khi dựng `deck = SlideDeckSpec(...)` tại `composer.py:463-472` (trước `return deck, trace` dòng `473`) → kiểm tra toàn bộ bài giảng và ghi kết quả vào `trace`.
- **Tính vào `source_hash` (`apps/api/app/domains/lectures/source.py`):**
  - `outline_source_hash` (`source.py:55-70`): bổ sung `lesson_type_id`, `activity_minutes`, `ability_level`, `pack_options` (đã `sort_keys=True` ở dòng `51`) → đổi tùy chọn lập tức bật `outline_outdated = True` (`lecture_view.py:132`).
  - `slides_source_hash` (`source.py:73-75`): đổi chữ ký nhận thêm `pack_options` (và `ability_level`) để các tùy chọn chỉ tác động lúc soạn slide cũng bật `slides_outdated = True` (`lecture_view.py:134-136`).
- **Tính phí (`apps/api/app/domains/lectures/pricing.py`):** Mọi feature kiểm tra CPU/Python có `extra_credits = 0` (nằm trong 10 credit soạn slide). Nếu về sau có feature gọi LLM/GPU riêng, `estimate_costs` (`pricing.py`) cộng `sum(f.extra_credits)` của các feature đang bật vào `slides_cost` trước khi mở hộp xác nhận chi phí.

## 5. Ví dụ JSON đầy đủ cho Toán & phần khác biệt của Ngữ văn

> *Nguồn năng lực:* Toán — CT GDPT môn Toán, TT 32/2018 (`https://storage-vnportal.vnpt.vn/edu-vtu/4803/2023/Thongtu32/3.-chuong-trinh-mon-toan.pdf`, tr. 9); Ngữ văn — CT GDPT môn Ngữ văn, TT 32/2018 (`https://storage-vnportal.vnpt.vn/edu-vtu/4803/2023/Thongtu32/2.-chuong-trinh-mon-ngu-van.pdf`, tr. 7–10). Tỷ lệ `%` thời gian theo loại tiết là quy ước thực tế (**chưa có nguồn** văn bản pháp quy).

```json
{
  "schema_version": 2,
  "id": "math",
  "name": "Toán học",
  "deprecated": false,
  "competencies": [
    { "id": "reasoning", "name": "Tư duy và lập luận toán học", "prompt_hint": "Chỉ rõ giả thiết, kết luận, điều kiện xác định." },
    { "id": "modeling", "name": "Mô hình hoá toán học", "prompt_hint": "Đưa tình huống thực tế về mô hình toán rồi đối chiếu lại." },
    { "id": "problem_solving", "name": "Giải quyết vấn đề toán học", "prompt_hint": "Giải mẫu từng bước, nêu lỗi sai dấu/đơn vị." },
    { "id": "communication", "name": "Giao tiếp toán học", "prompt_hint": "Giải nghĩa ký hiệu, đơn vị, đọc hiểu đồ thị." },
    { "id": "tools", "name": "Sử dụng công cụ, phương tiện học toán", "prompt_hint": "Dùng đồ thị, bảng biến thiên đúng số liệu." }
  ],
  "teaching_method": {
    "framework": "5E + Giải bài mẫu từng bước (Worked-Example)",
    "style_guidelines": "Tách công thức chính bằng LaTeX, giải nghĩa ký hiệu trước khi tính, mỗi slide tối đa 1 định lý.",
    "ability_profiles": {
      "foundation": "Chia nhỏ bước biến đổi, ưu tiên số nguyên đơn giản, nhấn mạnh lỗi sai dấu.",
      "standard": "Cân bằng định nghĩa, 1-2 ví dụ mẫu và bài tập chuẩn SGK.",
      "advanced": "Giảm bước tính cơ bản, thêm bài toán chứa tham số và câu hỏi lập luận."
    }
  },
  "options": [
    {
      "id": "exercise_count",
      "label": "Số bài tập",
      "type": "number",
      "default": null,
      "min": 0,
      "max": 20,
      "placeholder": "Tự động",
      "when_lesson_types": ["new_lesson", "practice", "review"],
      "effects": { "prompt_template": "Đưa đúng {value} bài tập tự luyện bám tài liệu.", "toggle_features": { "check_exercise_quota": true } }
    },
    {
      "id": "proof_depth",
      "label": "Mức chứng minh",
      "type": "select",
      "default": "intuition",
      "when_lesson_types": ["new_lesson"],
      "choices": [
        { "value": "intuition", "label": "Trực quan", "prompt_hint": "Giải thích định lý qua ví dụ và hình vẽ, không chứng minh dài." },
        { "value": "formal", "label": "Chứng minh đủ", "prompt_hint": "Trình bày chứng minh định lý theo từng bước logic." }
      ],
      "effects": { "prompt_template": "{choice_prompt_hint}" }
    },
    {
      "id": "verify_math",
      "label": "Kiểm tra biến đổi bằng SymPy",
      "type": "boolean",
      "default": true,
      "effects": { "toggle_features": { "sympy_verify_steps": true } }
    }
  ],
  "features": [
    { "id": "sympy_verify_steps", "stage": "post_chapter", "enabled_by_default": true, "params": { "max_steps_per_slide": 8 } },
    { "id": "check_exercise_quota", "stage": "post_deck", "enabled_by_default": false, "params": {} }
  ],
  "lesson_types": [
    {
      "id": "new_lesson",
      "label": "Bài mới",
      "activities": [
        { "id": "opening", "label": "Mở đầu", "role": "opening", "time_share": 0.1, "competency_ids": ["modeling"], "recommended_elements": ["objective_list"], "figure_kinds": [] },
        { "id": "knowledge", "label": "Kiến thức mới", "role": "knowledge", "time_share": 0.4, "competency_ids": ["reasoning", "communication"], "recommended_elements": ["theorem_box", "formula_legend"], "figure_kinds": ["function_graph", "variation_table", "geometry_2d", "solid_geometry", "data_chart"] },
        { "id": "practice", "label": "Luyện tập", "role": "practice", "time_share": 0.35, "competency_ids": ["problem_solving", "tools"], "recommended_elements": ["step_derivation", "pitfall_alert", "mini_quiz"], "figure_kinds": ["function_graph", "variation_table", "geometry_2d", "solid_geometry"] },
        { "id": "application", "label": "Vận dụng", "role": "application", "time_share": 0.15, "competency_ids": ["modeling"], "recommended_elements": ["key_takeaways", "mini_quiz"], "figure_kinds": ["data_chart", "geometry_2d"] }
      ],
      "extraction_rules": [
        { "kind": "theorem", "label": "Định nghĩa/Định lý", "keywords": ["định nghĩa", "định lý", "định lí", "tính chất"], "how_to_extract": "Trích nguyên văn, tách giả thiết/kết luận/điều kiện.", "on_missing": "warn", "required_element": "theorem_box" },
        { "kind": "formula", "label": "Công thức", "keywords": ["công thức"], "signal": "formula", "how_to_extract": "Đổi sang LaTeX chuẩn, ghi đủ ký hiệu và đơn vị.", "on_missing": "warn", "required_element": "formula_legend" },
        { "kind": "worked_example", "label": "Ví dụ giải mẫu", "keywords": ["ví dụ", "lời giải", "bài giải"], "how_to_extract": "Giữ nguyên đề, tách bước giải.", "on_missing": "generate_flagged", "required_element": "step_derivation" },
        { "kind": "exercise", "label": "Bài tập", "keywords": ["bài tập", "luyện tập"], "how_to_extract": "Giữ nguyên dữ kiện số của đề.", "on_missing": "generate_flagged", "required_element": null }
      ]
    },
    { "id": "practice", "label": "Luyện tập", "activities": [
      { "id": "opening", "label": "Nhắc công thức", "role": "opening", "time_share": 0.1, "competency_ids": ["communication"], "recommended_elements": ["formula_legend"], "figure_kinds": [] },
      { "id": "sample", "label": "Chữa mẫu", "role": "knowledge", "time_share": 0.2, "competency_ids": ["problem_solving"], "recommended_elements": ["step_derivation", "pitfall_alert"], "figure_kinds": ["function_graph", "geometry_2d"] },
      { "id": "drill", "label": "Luyện dạng", "role": "practice", "time_share": 0.55, "competency_ids": ["problem_solving", "tools"], "recommended_elements": ["step_derivation", "mini_quiz"], "figure_kinds": ["function_graph", "variation_table", "geometry_2d", "solid_geometry"] },
      { "id": "wrap", "label": "Chốt lỗi", "role": "application", "time_share": 0.15, "competency_ids": ["modeling"], "recommended_elements": ["pitfall_alert", "key_takeaways"], "figure_kinds": [] }
    ], "extraction_rules": [
      { "kind": "exercise", "label": "Hệ thống bài tập", "keywords": ["bài tập", "luyện tập"], "how_to_extract": "Giữ nguyên đề, xếp dễ đến khó.", "on_missing": "warn", "required_element": "step_derivation" }
    ]}
  ],
  "critic_rubric": [
    "Công thức LaTeX, dấu, điều kiện xác định và đơn vị khớp nguyên văn tài liệu.",
    "Lời giải mẫu có đủ từng bước biến đổi, không nhảy bước."
  ],
  "design": {
    "default_theme": "stem_blueprint",
    "background_motif": "blueprint_grid",
    "visual_style_prompt": "clean scientific vector illustration, crisp edges, isolated object on solid plain background, high contrast, no text, no numbers"
  }
}
```

**Phần khác biệt của gói Ngữ văn (`packages/subject-packs/builtin/literature.json`):**
- `competencies`: 2 năng lực (`language`: Năng lực ngôn ngữ; `literary`: Năng lực văn học).
- `lesson_types`: 5 loại tiết (`reading` Đọc hiểu, `vietnamese` Tiếng Việt, `writing` Viết, `speaking` Nói – nghe, `review` Ôn tập).
- `options` (2 tùy chọn, không có ô "Số bài tập"):
  1. `text_genre` (`select`, `when_lesson_types: ["reading"]`, choices: `tho` Thơ / `truyen` Truyện / `nghi_luan` Nghị luận / `thong_tin` Văn bản thông tin) → `effects.prompt_template` đổi hướng phân tích (ngắt dòng & vần nhịp cho Thơ; nhân vật & cốt truyện cho Truyện; luận điểm & dẫn chứng cho Nghị luận).
  2. `include_rubric` (`boolean`, default `true`, `when_lesson_types: ["writing", "speaking"]`) → `effects.enable_elements: ["checklist_rubric"]` (tạm dùng `objective_list` trước PR 4).
- `features`: `[{ "id": "verify_verbatim_quotes", "stage": "post_chapter", "enabled_by_default": true, "params": { "min_match_ratio": 0.95 } }]` (cấm AI chế lời thơ/đoạn trích).

## 6. Cập nhật cách chia PR (nhỏ, PR 1 chạy thật ở trang Tài liệu với Toán)

1. **PR 1 — Nền tảng `packages/subject-packs` + Docker/CI + `options` trên trang Tài liệu (Toán):**
   - Tạo `packages/subject-packs/{catalog/renderers.json,builtin/general.json,builtin/math.json,SOURCES.md}`; sửa `context: .` ở `docker-compose.yml`, `docker-compose.prod.yml`, `.github/workflows/app-images.yml` và `COPY packages/subject-packs` ở `apps/api/Dockerfile`.
   - Thêm loader v2, `upgrade_v1_to_v2`, 7 gói cũ (`deprecated: true`), kiểm tra `pack_options` ở `routes_lecture.py`; migration thêm `lesson_type_id`, `activity_minutes`, `ability_level`, `pack_options` trên `lectures`.
   - Tạo bộ hiển thị chung `PackOptionsFields.tsx` và nối trang Tài liệu: chọn môn Toán thấy ngay Loại tiết, Chia thời gian, Sức học và 2–3 tùy chọn riêng của Toán vừa khung 1366×768.
   - *Test:* Pytest validate JSON + `pack_options` + smoke test Docker; Playwright đổi môn/loại tiết trên 1366×768.
2. **PR 2 — Sổ đăng ký `pack_features.py` + Nối 3 điểm `composer.py` + `source_hash`:**
   - Tạo `pack_features.py` với `sympy_verify_steps`, `verify_verbatim_quotes`, `check_exercise_quota`; gắn vào `composer.py:305,1002,472`; nạp `competencies`, `extraction_rules` (`required_element`), `options.effects` vào prompt; cập nhật `outline_source_hash` & `slides_source_hash` (`source.py:55-75`).
   - *Test:* Pytest unit cho từng feature (SymPy phát hiện bước biến đổi sai, quote phát hiện lệch thơ), test `outline_outdated`/`slides_outdated` khi đổi `pack_options`.
3. **PR 3 — 10 gói môn còn lại + `verify_chem_balance`, `verify_code_syntax` + Gói tự tạo v2:**
   - Thêm 10 file JSON môn học kèm `options` & `features` riêng; thêm `schema_version` & `definition_json` trên `subject_packs`; cập nhật `routes_packs.py` (từ chối `422` feature lạ / option không có `effects`) và UI quản lý gói.
   - *Test:* Pytest toàn bộ 12 JSON khớp schema & registry; test nâng cấp gói tự tạo v1 không làm hỏng bài cũ.
4. **PR 4 — Bổ sung 3 khối slide mới đợt đầu (web, Remotion, PPTX, Pillow):**
   - Thực hiện 3 khối mới đã chốt (`annotated_excerpt` và 2 khối tiếp theo) trên `slide_spec.py`, `catalog/renderers.json`, `packages/design-system`, `pptx_exporter.py`, `slide_renderer.py`.
   - *Test:* Unit test layout/fit `design-system`, Pytest xuất PPTX + Pillow fallback.
