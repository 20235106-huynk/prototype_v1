# Vòng 2: Phản biện và quy tắc lấy thông tin cho gói môn

> **Nguồn đối chiếu chương trình (theo URL điều phối viên cung cấp):** CT Toán 2018 (`https://dienbien.edu.vn/uploads/doi-moi-chuong-trinh-gdpt/3ct_toan.pdf`), CT Ngữ văn 2018 (`https://storage-vnportal.vnpt.vn/edu-vtu/4803/2023/Thongtu32/2.-chuong-trinh-mon-ngu-van.pdf`), CT Hóa học 2018 (`https://o2.edu.vn/wp-content/uploads/2021/07/chuong-trinh-giao-duc-pho-thong-mon-hoa-hoc.pdf`). Tỷ lệ `%` thời gian theo từng loại tiết là quy ước sư phạm (**chưa có nguồn** văn bản quy định cứng).

## 1. Trả lời dứt khoát từ A đến K

- **A — Đồng ý 100% với điều phối viên: khối bắt buộc phải gắn điều kiện với thông tin đã lấy được.** Viết luật bằng trường `bind_element` và `require_if_extracted: true` ngay trên từng quy tắc trích xuất (chi tiết ở mục 3): chỉ khi tài liệu thật sự có thông tin đó thì mới bắt buộc AI dùng khối tương ứng; thiếu thì bỏ ràng buộc, cấm AI bịa.
- **B — Phân tầng thời điểm "Hỏi giáo viên" theo mức rủi ro:**
  1. *Trước khi bấm tạo (trang Tài liệu):* Chỉ cảnh báo nhẹ bằng kiểm tra nhanh không tốn AI (`missing_inputs`).
  2. *Bước Duyệt dàn ý (thời điểm chính):* Hỏi giáo viên về các mục `ask_at_outline` (thiếu đoạn trích gốc, thiếu định lý, thiếu quy trình thí nghiệm) với 2 nút 1 chạm: **Dán bổ sung** hoặc **Bỏ qua / để khung trống**. Nếu giáo viên bật Tạo nhanh (bỏ qua dàn ý), tự rơi về `leave_blank` cho nội dung nguyên văn/an toàn và `ai_generate_flagged` cho câu hỏi/ví dụ.
  3. *Sau khi soạn (trang Slide):* Mục AI tự bổ sung (`ai_generate_flagged`) hoặc khung để trống đều gắn `needs_review` để giáo viên duyệt/điền ngay trên slide.
- **C — Chọn 1 bước AI trích xuất riêng ngay đầu luồng (+1 lần gọi LLM cấu trúc JSON cho cả bài, 0 lần gọi thêm khi soạn từng chương).** Lý do: (1) kiểm chứng nguyên văn bằng code trước khi tốn 10 credit soạn slide; (2) phát hiện thiếu thông tin để hỏi ở bước Duyệt dàn ý; (3) dùng chung 1 bảng `extracted_facts` cho dàn ý, các chương (`_draft_chapter_slides`) và thẩm định (`_review_chapter`), tránh mỗi chương trích lệch nhau.
- **D — Chọn mỗi gói trong 12 gói viết ĐỦ thành 1 file JSON độc lập, BÁC `extends` + deep-merge lúc chạy.** Chỉ dùng chung 2 danh mục phẳng (`catalog/elements.json`, `catalog/renderers.json`) và 1 mẫu khởi tạo sao chép khi tạo gói mới. Đọc 1 file thấy trọn vẹn 1 môn, không sợ sửa `general` làm vỡ âm thầm 11 môn khác.
- **E — BÁC `ui_controls`.** Trang Tài liệu đọc thẳng `lesson_types[]` và `activities[]` của gói để vẽ ô "Loại tiết" và "Chia thời gian"; bỏ mọi cờ UI thừa dễ lệch với dữ liệu thật.
- **F — Chọn tên và thứ tự hoạt động tự do theo môn, nhưng mỗi hoạt động bắt buộc khai báo `role` trong 4 vai trò cố định (`opening | knowledge | practice | application`).** Giữ tương thích với `slide_weight` (`outline_rules.py:26`) và khung Công văn 5512, đồng thời cho phép Ngữ văn/Tiếng Anh đặt đúng tên hoạt động đặc thù.
- **G — Chọn tối đa 3 khối mới cho đợt đầu (xếp hạng ích lợi cho 6 khối ở vòng 1):**
  1. **`annotated_excerpt`** *(Chọn 1/3)*: Đoạn trích thơ/văn giữ ngắt dòng + cột chú giải song song. Dùng cho cả Ngữ văn (Đọc hiểu) lẫn Tiếng Anh (đọc hiểu đánh dấu từ khóa — thay luôn cho `reading_passage`).
  2. **`checklist_rubric`** *(Chọn 2/3)*: Bảng kiểm / tiêu chí tự đánh giá. Dùng chung nhiều môn (Ngữ văn Viết & Nói–Nghe, Hóa/Lý/Sinh báo cáo thực hành, Tin học/Công nghệ chấm sản phẩm). Không có khối nào trong 19 khối thay được.
  3. **`fill_in_blank`** *(Chọn 3/3)*: Bài tập điền khuyết / chia từ (ẩn đáp án khi đứng lớp). Phủ dạng bài phổ biến nhất của Tiếng Anh, Thực hành tiếng Việt và điền chất/hệ số Hóa học.
  - *3 khối hoãn và cách thay bằng khối đang có:* (4) `chemical_equation` → tạm dùng `formula_legend` (LaTeX `\xrightarrow{t^\circ}` + giải nghĩa chất/hiện tượng) + `pitfall_alert`; (5) `experiment_procedure` → tạm dùng `flow_diagram` (bước làm) + `pitfall_alert` (`severity: "danger"` cho an toàn) + `cause_effect_matrix` (Hiện tượng / Giải thích); (6) `reading_passage` → dùng chung `annotated_excerpt`.
- **H — Không ghi tên thư viện lặp lại trong từng gói môn; đặt bảng năng lực kỹ thuật duy nhất tại `catalog/renderers.json`.** Gói môn chỉ khai báo khối và `figure_kinds` được dùng. `renderers.json` khai báo giới hạn thật (`max_latex_chars: 500`, yêu cầu binary `tectonic`...) để máy chủ tự động kiểm tra trước khi render, tự ẩn loại hình nếu môi trường thiếu công cụ và báo rõ lúc giáo viên tạo gói riêng.
- **I — Đặt trường `provenance` ngay trong dữ liệu gói ở cấp `competencies` và từng `lesson_type`:** `basis: "official_curriculum" | "pedagogical_practice" | "default_estimate"` và `ref: "<URL hoặc mã văn bản>"`. Ẩn ở trang Tài liệu, chỉ hiện nhãn ngắn trong trang quản lý/sửa gói để người sửa biết mục nào là gợi ý tạm đặt.
- **J — Đồng ý 100%:** Chỉ dẫn URL văn bản gốc cụ thể (như các PDF ở đầu bài), không dẫn trang chủ chung; mục nào chưa có văn bản thì ghi rõ `"chưa có nguồn"`.
- **K — Giữ 7 gói cũ làm `legacy_packs` (ẩn khỏi danh sách tạo bài mới, vẫn mở và sửa bài cũ bình thường).** Không tự ép `stem_math_physics` sang Toán vì bài cũ có thể là Lý hoặc Hóa; chỉ hiện gợi ý 1 dòng trên trang Tài liệu cho giáo viên tự chuyển khi muốn. Gói tự tạo v1 trong DB tự chuyển lúc đọc (`upgrade_v1_to_v2`) thành 1 loại tiết `"Bài học chung"` giữ nguyên toàn bộ cấu hình cũ.

---

## 2. Phản biện hai bài vòng 1 (đã kiểm tra lại dẫn chứng)

### Bài `1-cau-truc-goi.md` (3 điểm yếu/sai)
1. **Đặt `elements.required` cứng tách rời dữ liệu trích xuất (gây AI bịa):** Trong `math.json` (`1-cau-truc-goi.md:74,89,93`), hoạt động `knowledge` ép `theorem_box`, `review.systematize` ép `formula_legend`, `practical.guide` ép `flow_diagram` dù `review` và `practical` để `"extraction_rules": []` rỗng! Khi tài liệu không có định lý hay quy trình, `deterministic_checks` sẽ ép AI bịa.
2. **Dẫn trang chủ chung và trích lệch dòng code:** Mục 2.1 dẫn `https://hcm.edu.vn`, `https://phapluat.gov.vn`, `https://haiphong.edu.vn` (trang chủ, không phải URL văn bản). Về code: `element_prompt.py:217` là `ELEMENT_DESCRIPTIONS`, còn `element_rule` ở dòng `222` và `filter_ai_elements` ở dòng `245` (không phải `239` như ghi ở bảng mục 1).
3. **Kế thừa `extends` + deep-merge và `ui_controls` làm phức tạp không cần thiết:** Chỉ có 12 gói nhưng dùng gộp sâu theo `id` khiến khó đọc và dễ gây lỗi dây chuyền khi sửa gói cha.

### Bài `1-chuong-trinh.md` (3 điểm yếu/sai)
1. **Toàn bộ nguồn dẫn đều là trang chủ chung:** Mục 2 dẫn `https://moet.gov.vn`, `https://thuvienphapluat.vn`, `https://haiphong.edu.vn`, không có URL tới văn bản Thông tư 32/2018 hay Công văn 5512.
2. **Gộp "Sinh học & KHTN" vào 1 gói gây vỡ trải nghiệm giáo viên THCS:** KHTN THCS tích hợp cả Lý, Hóa, Sinh; tác giả phải tự viết *"phân môn Lý/Hóa của KHTN dùng gói Vật lí/Hóa học khi cần"* — buộc 1 giáo viên dạy KHTN phải nhảy qua 3 gói khác nhau. Hợp lý hơn là gói KHTN giữ riêng bộ hình/luật dùng chung hoặc phân loại tiết rõ, còn Sinh học THPT đứng độc lập nếu cần tách.
3. **Lệch nhỏ về dẫn chứng code và thiếu ánh xạ vai trò hoạt động:** Mục 1 ghi `packs.py:64-292` (thực tế `BUILTIN_SUBJECT_PACKS` bắt đầu tại `packs.py:61`); danh sách loại tiết chưa gắn về 4 vai trò cốt lõi của `outline_rules.py:13,26` nên chưa dùng trực tiếp được cho bộ tính số slide.

---

## 3. Trọng tâm (A, B, G): Quy tắc lấy thông tin trọn vẹn cho Toán & Ngữ văn

**Quy ước lược đồ dùng làm dữ liệu thật:** Mỗi quy tắc trích xuất gồm `id`, `activity_role` (`opening|knowledge|practice|application`), `mode` (`verbatim|summary`), `on_missing` (`ask_at_outline|leave_blank|ai_generate_flagged`), `quick_fallback` (khi bỏ qua duyệt dàn ý), `bind_element` (khối **bắt buộc dùng chỉ khi trích được `id` này**; `null` nếu không ép khối), `prompt_rule` (cách lấy).

### 3.1. Môn Toán — 4 loại tiết

```yaml
subject: math
lesson_types:
  - id: new_lesson # Bài kiến thức mới (Mở đầu 10% -> Kiến thức 45% -> Luyện tập 30% -> Vận dụng 15%)
    provenance: { basis: pedagogical_practice, ref: "chưa có nguồn tỷ lệ %" }
    extraction_rules:
      - { id: opening_problem, activity_role: opening, mode: summary, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: null, prompt_rule: "Lấy tình huống thực tế mở bài nếu có." }
      - { id: theorem, activity_role: knowledge, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: theorem_box, prompt_rule: "Trích nguyên văn định nghĩa/định lý, tách rõ giả thiết, kết luận và điều kiện xác định." }
      - { id: formula, activity_role: knowledge, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: formula_legend, prompt_rule: "Đổi công thức sang LaTeX chuẩn, liệt kê đủ ký hiệu và đơn vị/miền xác định." }
      - { id: worked_example, activity_role: practice, mode: verbatim, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: step_derivation, prompt_rule: "Giữ nguyên đề ví dụ, tách lời giải thành từng bước biến đổi có giải thích." }
      - { id: exercise, activity_role: practice, mode: verbatim, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: mini_quiz, prompt_rule: "Giữ nguyên số liệu đề bài tập tự luyện; nếu có bẫy sai dấu/điều kiện thì gắn pitfall_alert." }
      - { id: real_application, activity_role: application, mode: summary, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: null, prompt_rule: "Lấy bài toán ứng dụng thực tiễn cuối bài." }

  - id: practice # Luyện tập (Nhắc kiến thức 15% -> Chữa mẫu 25% -> Luyện theo dạng 45% -> Chốt lỗi 15%)
    provenance: { basis: pedagogical_practice, ref: "chưa có nguồn tỷ lệ %" }
    extraction_rules:
      - { id: key_formulas, activity_role: opening, mode: verbatim, on_missing: leave_blank, quick_fallback: leave_blank, bind_element: formula_legend, prompt_rule: "Trích các công thức/tính chất cần dùng lại trong tiết luyện tập." }
      - { id: sample_solution, activity_role: knowledge, mode: verbatim, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: step_derivation, prompt_rule: "Lấy 1-2 bài tiêu biểu làm mẫu theo từng dạng toán." }
      - { id: graded_exercises, activity_role: practice, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: mini_quiz, prompt_rule: "Lấy hệ thống bài tập giữ nguyên dữ kiện số, xếp từ dễ đến khó." }
      - { id: common_mistakes, activity_role: application, mode: summary, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: pitfall_alert, prompt_rule: "Trích hoặc rút ra 1-2 lỗi hay sai (điều kiện, dấu, đơn vị)." }

  - id: review # Ôn tập chương (Khởi động 10% -> Hệ thống hóa 35% -> Luyện tổng hợp 45% -> Chốt bẫy 10%)
    provenance: { basis: pedagogical_practice, ref: "chưa có nguồn tỷ lệ %" }
    extraction_rules:
      - { id: chapter_concepts, activity_role: knowledge, mode: summary, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: cause_effect_matrix, prompt_rule: "Hệ thống hóa các khái niệm/dạng toán và mối liên hệ trong chương." }
      - { id: formula_sheet, activity_role: knowledge, mode: verbatim, on_missing: leave_blank, quick_fallback: leave_blank, bind_element: formula_legend, prompt_rule: "Gom các công thức cốt lõi của chương kèm điều kiện áp dụng." }
      - { id: mixed_problems, activity_role: practice, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: step_derivation, prompt_rule: "Lấy bài tập ôn tập cuối chương giữ nguyên đề." }
      - { id: exam_pitfalls, activity_role: application, mode: summary, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: pitfall_alert, prompt_rule: "Tóm tắt lỗi hay mất điểm khi làm bài kiểm tra chương." }

  - id: practical # Thực hành & trải nghiệm (Giao nhiệm vụ 10% -> Quy trình 20% -> Thực hành 55% -> Báo cáo 15%)
    provenance: { basis: default_estimate, ref: "chưa có nguồn trình tự 45 phút" }
    extraction_rules:
      - { id: task_brief, activity_role: opening, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: objective_list, prompt_rule: "Trích mục tiêu, dụng cụ/phần mềm và yêu cầu sản phẩm thực hành." }
      - { id: procedure_steps, activity_role: knowledge, mode: summary, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: flow_diagram, prompt_rule: "Tách quy trình đo đạc/vẽ/tính thành 3-5 bước ngắn." }
      - { id: sample_data, activity_role: practice, mode: verbatim, on_missing: leave_blank, quick_fallback: leave_blank, bind_element: stat_cards, prompt_rule: "Giữ nguyên bảng số liệu mẫu nếu tài liệu có." }
      - { id: report_criteria, activity_role: application, mode: verbatim, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: checklist_rubric, prompt_rule: "Lấy tiêu chí đánh giá sản phẩm thực hành." }
```

### 3.2. Môn Ngữ văn — 4 loại tiết

```yaml
subject: literature
lesson_types:
  - id: reading # Đọc hiểu văn bản (Bối cảnh 15% -> Đọc & Khám phá 50% -> Tổng kết 20% -> Kết nối 15%)
    provenance: { basis: pedagogical_practice, ref: "chưa có nguồn tỷ lệ %" }
    extraction_rules:
      - { id: literary_knowledge, activity_role: opening, mode: verbatim, on_missing: leave_blank, quick_fallback: leave_blank, bind_element: theorem_box, prompt_rule: "Trích tri thức ngữ văn (thể loại, khái niệm), tác giả, xuất xứ, hoàn cảnh sáng tác." }
      - { id: text_excerpt, activity_role: knowledge, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: annotated_excerpt, prompt_rule: "Trích NGUYÊN VĂN đoạn thơ/văn tiêu biểu (giữ ngắt dòng thơ) kèm nguồn; cấm tự chế lời thơ." }
      - { id: textbook_questions, activity_role: knowledge, mode: verbatim, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: null, prompt_rule: "Giữ nguyên câu hỏi tìm hiểu bài trong SGK." }
      - { id: artistic_analysis, activity_role: practice, mode: summary, on_missing: leave_blank, quick_fallback: leave_blank, bind_element: cause_effect_matrix, prompt_rule: "Gắn từng chi tiết/biện pháp nghệ thuật với tác dụng nội dung theo tài liệu." }
      - { id: reading_to_writing, activity_role: application, mode: verbatim, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: key_takeaways, prompt_rule: "Lấy đề viết ngắn kết nối đọc-viết ở cuối bài." }

  - id: vietnamese_practice # Thực hành tiếng Việt (Nhận diện 15% -> Quy tắc 25% -> Luyện tập 45% -> Vận dụng 15%)
    provenance: { basis: pedagogical_practice, ref: "chưa có nguồn tỷ lệ %" }
    extraction_rules:
      - { id: language_examples, activity_role: opening, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: source_quote, prompt_rule: "Trích nguyên văn câu/đoạn ngữ liệu minh họa hiện tượng tiếng Việt." }
      - { id: language_rule, activity_role: knowledge, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: theorem_box, prompt_rule: "Trích nguyên văn khái niệm/quy tắc tiếng Việt trong khung Tri thức ngữ văn." }
      - { id: drill_exercises, activity_role: practice, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: fill_in_blank, prompt_rule: "Lấy nguyên văn bài tập điền từ/chữa lỗi/phân tích câu trong SGK." }
      - { id: error_examples, activity_role: practice, mode: verbatim, on_missing: leave_blank, quick_fallback: leave_blank, bind_element: error_correction_pair, prompt_rule: "Trích cặp câu sai - cách sửa nếu bài dạy về sửa lỗi diễn đạt." }

  - id: writing # Thực hành Viết (Phân tích mẫu 25% -> Lập dàn ý 30% -> Viết 30% -> Bảng kiểm 15%)
    provenance: { basis: pedagogical_practice, ref: "chưa có nguồn tỷ lệ %" }
    extraction_rules:
      - { id: genre_requirements, activity_role: opening, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: objective_list, prompt_rule: "Trích yêu cầu đối với kiểu bài viết trong SGK." }
      - { id: model_text, activity_role: knowledge, mode: verbatim, on_missing: leave_blank, quick_fallback: leave_blank, bind_element: annotated_excerpt, prompt_rule: "Trích bài viết tham khảo và các thẻ chỉ dẫn bố cục bên lề SGK." }
      - { id: writing_process, activity_role: practice, mode: summary, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: flow_diagram, prompt_rule: "Tóm tắt 4 bước viết (Chuẩn bị -> Tìm ý, lập dàn ý -> Viết -> Chỉnh sửa)." }
      - { id: writing_rubric, activity_role: application, mode: verbatim, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: checklist_rubric, prompt_rule: "Trích nguyên văn bảng kiểm đánh giá bài viết trong SGK." }

  - id: speaking_listening # Nói và nghe (Xác định đề tài 15% -> Chuẩn bị 25% -> Trình bày 40% -> Phản hồi 20%)
    provenance: { basis: pedagogical_practice, ref: "chưa có nguồn tỷ lệ %" }
    extraction_rules:
      - { id: speaking_topic, activity_role: opening, mode: verbatim, on_missing: ask_at_outline, quick_fallback: leave_blank, bind_element: objective_list, prompt_rule: "Trích đề tài nói, đối tượng người nghe và mục đích giao tiếp." }
      - { id: speaking_outline, activity_role: knowledge, mode: summary, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: flow_diagram, prompt_rule: "Lấy khung dàn ý bài nói (Mở đầu - Nội dung chính - Kết thúc)." }
      - { id: interaction_cues, activity_role: practice, mode: summary, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: cause_effect_matrix, prompt_rule: "Lấy bảng hướng dẫn vai trò Người nói - Người nghe." }
      - { id: speaking_rubric, activity_role: application, mode: verbatim, on_missing: ai_generate_flagged, quick_fallback: ai_generate_flagged, bind_element: checklist_rubric, prompt_rule: "Trích bảng kiểm đánh giá bài nói và nghe trong SGK." }
```

### 3.3. Thử nghiệm quy tắc trên 2 tình huống tài liệu thiếu
1. **Toán (`new_lesson`) — Giáo viên tải nhầm 2 trang chỉ có bài tập tự luyện và bảng công thức, KHÔNG có định lý và KHÔNG có ví dụ giải mẫu:**
   - *Bước trích xuất (+1 LLM call):* Trả `theorem = null`, `formula = found`, `worked_example = null`, `exercise = found`.
   - *Áp luật A & B:* Vì `theorem = null` → bỏ ràng buộc `theorem_box` (AI không bịa định lý); vì `theorem.on_missing = ask_at_outline` → màn hình **Duyệt dàn ý** hiện nhắc: *"Tài liệu chưa có Định nghĩa/Định lý — [Dán bổ sung] hoặc [Đổi sang loại tiết Luyện tập]"*. Vì `formula = found` → bắt buộc dùng `formula_legend`. Vì `worked_example.on_missing = ai_generate_flagged` → AI chọn 1 bài từ `exercise` có sẵn để giải mẫu bằng `step_derivation` và gắn `needs_review`.
2. **Ngữ văn (`reading`) — Giáo viên chỉ tải trang hướng dẫn câu hỏi và tiểu sử tác giả, THIẾU đoạn trích thơ nguyên văn:**
   - *Bước trích xuất:* Trả `literary_knowledge = found`, `text_excerpt = null`, `textbook_questions = found`.
   - *Áp luật A & B:* Vì `text_excerpt = null` → không ép AI sinh thơ trong `annotated_excerpt`; `on_missing = ask_at_outline` → màn hình **Duyệt dàn ý** hiện cảnh báo rõ: *"Thiếu đoạn trích văn bản gốc (AI không tự bịa thơ/văn) — [Dán đoạn trích nguyên văn] hoặc [Để khung trống tự điền trên slide]"*. Nếu giáo viên chạy Tạo nhanh, `quick_fallback = leave_blank` giữ nguyên khung trống kèm cờ `needs_review`, bảo vệ tuyệt đối độ chính xác văn bản gốc.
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
