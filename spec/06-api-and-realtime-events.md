# 06. Danh Sách REST API & Sự Kiện Thời Gian Thực (SSE)

- **Địa chỉ gốc khi chạy local**: `http://localhost:8000/api/v1`
- **Tài liệu thử nghiệm trực tiếp**: `http://localhost:8000/docs`
- **Kiểu dữ liệu TypeScript tương ứng**: [`packages/design-system/src/types/`](../packages/design-system/src/types/)

---

## 1. Bảng tổng hợp các Endpoint

### 1.1. Tài khoản & Đăng nhập (`/api/v1/auth`)
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `POST` | `/auth/login` | Công khai | Đăng nhập bằng `email` và `password`, nhận `access_token` & `refresh_token` |
| `POST` | `/auth/register` | Công khai* | Tự đăng ký tài khoản (mặc định trả `403`, chỉ mở khi bật `ALLOW_PUBLIC_REGISTRATION=true`) |
| `POST` | `/auth/refresh` | Công khai | Đổi `refresh_token` lấy cặp token mới |
| `GET` | `/auth/me` | Đã đăng nhập | Lấy thông tin người dùng hiện tại và số dư `credit_balance` |
| `POST` | `/auth/logout-all` | Đã đăng nhập | Tăng `session_version` để hủy mọi access token, refresh token và phiên `/admin` cũ (`204`) |

### 1.2. Quản trị người dùng (`/api/v1/admin`) — Chỉ dành cho `role = admin`
| Method | Đường dẫn | Chức năng |
| :--- | :--- | :--- |
| `GET` | `/admin/users` | Xem danh sách toàn bộ tài khoản |
| `POST` | `/admin/users` | Tạo tài khoản mới kèm số `initial_credits` ban đầu |
| `PATCH` | `/admin/users/{user_id}` | Sửa tên, khóa/mở tài khoản (`is_active`), đổi quyền hoặc đặt lại mật khẩu |
| `POST` | `/admin/users/{user_id}/credits` | Cộng thêm (`amount > 0`) hoặc trừ bớt (`amount < 0`) credit và lưu lịch sử |

### 1.3. Ví Credit & Gói môn học (`/api/v1/credits`, `/api/v1/packs`)
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `GET` | `/credits` | Đã đăng nhập | Xem số dư hiện tại và 50 giao dịch cộng/trừ gần nhất |
| `GET` | `/packs` | Tùy chọn JWT | Trả danh sách 7 gói môn học có sẵn + gói công khai (+ các gói riêng của user nếu gửi kèm JWT) |
| `POST` | `/packs/generate-draft` | Đã đăng nhập | Nhờ LLM tự host gợi ý bản nháp `SubjectPackDraft` đầy đủ từ tên môn học, đối tượng học và vài dòng mô tả |
| `POST` | `/packs` | Đã đăng nhập | Lưu gói môn học tùy chỉnh vào bảng `subject_packs` (`201 Created`) |
| `POST` | `/packs/{slug}/copy` | Đã đăng nhập | "Tạo bản của tôi": chép gói có sẵn, gói công khai hoặc gói của mình thành gói riêng, kèm `standards` (`201`; không xem được thì `404`) |
| `PUT` | `/packs/{slug}` | Chủ sở hữu / Admin | Cập nhật nội dung gói môn học tùy chỉnh; không gửi `standards` thì giữ tiêu chuẩn đang có. Chỉ Admin đổi được `is_public`, không gửi thì giữ nguyên. Admin gửi `is_public = true` cho gói riêng của giáo viên thì nội dung gửi lên được lưu thành **một bản sao công khai** không gắn với tài khoản nào (mọi Admin đều sửa được) và trả về bản sao đó (`id` mới); gói gốc không đổi, vẫn riêng tư, giáo viên sửa và xóa bình thường. Mỗi gói gốc chỉ có một bản sao: công khai lần nữa thì `409`, muốn cập nhật thì sửa thẳng bản sao, hoặc xóa nó rồi công khai lại |
| `DELETE` | `/packs/{slug}` | Chủ sở hữu / Admin | Xóa gói môn học tùy chỉnh (không cho phép xóa 7 gói mặc định của hệ thống) |

### 1.4. Chương trình dạy do người dùng nạp (`/api/v1/curricula`) (`PR-FLOW-12`)
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `GET` | `/curricula` | Đã đăng nhập | Chương trình của mình và các bản công khai |
| `POST` | `/curricula` | Đã đăng nhập | Tạo từ file (`.xlsx`, `.docx`, `.pdf`, `.txt`, `.md` kèm khoảng trang), chữ dán vào, hoặc bảng rỗng để nhập tay. Có file hoặc chữ thì AI tách bảng chạy nền (`202`, tách theo chặng nếu bảng dài; miễn phí trong hạn mức ngày, vượt ngưỡng thu 1 credit) |
| `GET` | `/curricula/quota` | Đã đăng nhập | `{free_left, cost}`: lượt tách bảng miễn phí còn hôm nay và phí nếu nạp bây giờ. `POST /curricula` nhận `expected_cost`; phí thật khác đi thì `409 cost_changed`, không trừ tiền |
| `GET` | `/curricula/{id}` | Chủ sở hữu / bản công khai | Trạng thái và danh sách bài kèm số tiết, trang nguồn, yêu cầu cần đạt. Mỗi bài có sẵn `duration_minutes`, `suggested_page_start`, `suggested_page_end` do máy chủ tính từ số tiết và trang nguồn (`null` khi không suy ra được) |
| `PUT` | `/curricula/{id}` | Chủ sở hữu / Admin | Lưu bảng đã sửa; đặt `status = ready` khi giáo viên duyệt. Chỉ Admin đặt được `is_public` |
| `DELETE` | `/curricula/{id}` | Chủ sở hữu / Admin | Xóa chương trình; bài giảng đã tạo không bị ảnh hưởng. Đang tách bảng mà còn trong hàng đợi thì hoàn phí và trả lại lượt, đã bắt đầu tách thì không |

- `POST`: bảng rỗng trả `201` (`draft`), có nguồn trả `202` (`extracting`). Chỉ gửi file hoặc chữ, không cả hai; nguồn không đọc được trả `422` trước khi thu phí. PDF dài hơn giới hạn phải kèm khoảng trang.
- `PUT`: bài gửi kèm `id` được sửa tại chỗ (giữ liên kết với bài giảng), không có `id` thì tạo mới, `item_index` đánh lại theo vị trí. Đang `extracting` trả `409`; `ready` cần ít nhất một bài có tên.
- `DELETE` khi đang `extracting` thì hoàn phí của lần tách.

### 1.5. Tài liệu đầu vào (`/api/v1/materials`)
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `POST` | `/materials/upload` | Đã đăng nhập | Gửi `multipart/form-data` (1 file tài liệu `.pdf`, `.docx`, `.pptx`, `.md`, `.txt` hoặc **1..30 file ảnh chụp trang sách** `.png`, `.jpg`, `.jpeg`, `.webp` gộp thành một học liệu nhiều trang, tổng ≤ 25 MB) → đọc chữ, quét OCR và đánh mục lục `sec_XX` (> 3 trang cần OCR thì lưu file, trả ngay `indexing_status = "processing"` rồi đọc nền). PDF dài hơn giới hạn chỉ trả `page_count`, chờ chọn khoảng trang (`PR-FLOW-10`) |
| `POST` | `/materials/{material_id}/pages` | Đã đăng nhập | Đọc thêm khoảng `page_start`–`page_end` (tối đa 30 trang); trang đã đọc không đọc lại; tài liệu cũ có mục mà `pages_read` rỗng thì trả nguyên, vì đã đọc cả file (`PR-FLOW-10`). > 3 trang cần OCR thì đọc nền như lúc tải lên. Lần đọc nền bị lỗi thì gọi lại đường dẫn này, trang đã OCR xong không quét lại. Đang đọc nền: hỏi đúng các trang đang đọc thì trả nguyên trạng thái, hỏi trang khác thì `409` |
| `GET` | `/materials/{material_id}/pages/{page}/preview` | Đã đăng nhập | Ảnh nhỏ của một trang để xác nhận đúng khoảng (`PR-FLOW-10`) |
| `GET` | `/materials/{material_id}/thumbnails` | Đã đăng nhập | Ảnh thu nhỏ của tối đa 12 trang PDF tính từ `page_start`, cho cột trang ở màn hình Tài liệu; trang không vẽ được thì `image` là `null` |
| `GET` | `/materials/{material_id}/images` | Đã đăng nhập | Hình gốc lấy từ PDF, DOCX, PPTX kèm mục `sec_XX` gần nhất, sắp theo trang; chỉ chủ tài liệu xem được (`PR-PIPE-10`) |
| `GET` | `/materials` | Đã đăng nhập | Liệt kê các tài liệu đã tải lên của tài khoản |
| `GET` | `/materials/{material_id}` | Đã đăng nhập | Chi tiết tài liệu, gồm `indexing_status` (`ready`, `processing`, `failed`), `indexing_error` và `indexing_progress` (khoảng trang của lần đọc nền, số trang đã OCR). Web hỏi lại mỗi 2 giây khi đang `processing` (`PR-PIPE-02`) |
| `DELETE` | `/materials/{material_id}` | Đã đăng nhập | Xóa tài liệu (`204`), rồi dọn file gốc và hình đã tách. Còn bài giảng dùng thì `409 material_in_use`; hình đã đưa lên slide là bản chép riêng nên không mất (`PR-PIPE-09`) |

### 1.6. Bài giảng theo từng bước (`/api/v1/lectures`)
Thiết kế theo [11-user-flow.md](11-user-flow.md), làm ở các thẻ `PR-FLOW-*`. Mọi đường dẫn yêu cầu đăng nhập và quyền sở hữu bài giảng. Các lệnh chạy AI trả `202 Accepted` kèm `job` vừa tạo, và trả `409` nếu bài đang có lần chạy khác.

Phí của `outline`, `narration`, `narration/preview` và `videos` có thể đổi giữa lúc web hỏi `estimate` và lúc giáo viên bấm (tab khác vừa dùng hết lượt miễn phí, slide vừa sửa). Các lệnh này nhận `expected_cost` tùy chọn là số credit giáo viên vừa đồng ý; phí thật khác đi thì `409 cost_changed`, không trừ tiền. Các lệnh AI còn lại có giá cố định nên không cần.

| Method | Đường dẫn | Credit | Chức năng |
| :--- | :--- | :---: | :--- |
| `POST` | `/lectures` | 0 | Tạo bài nháp (`201`), cho phép tạo sớm ngay cả khi `material_id` chưa gắn hoặc đang chờ đọc OCR |
| `GET` | `/lectures` | 0 | Danh sách 500 bài gần nhất, kèm lần chạy đang hoạt động hoặc lần lỗi gần nhất |
| `GET` | `/lectures/{lecture_id}` | 0 | Thông tin bài, dàn ý, slide, lần chạy hiện tại, video mới nhất cùng các cờ `outline_outdated`, `slides_outdated`, `video_outdated`. Slide cần giáo viên xem lại lời đọc nằm ở `missing_narration_slide_ids` (chưa có lời), `stale_narration_slide_ids` (slide đã đổi sau khi có lời) và `symbol_narration_slide_ids` (lời còn ký hiệu mà máy không đọc thành tiếng được: LaTeX, mũi tên, Markdown). `source_sections` (mã, tên, trang của các mục tài liệu trong bài); `active_run_typical_seconds` (trung vị thời gian 20 lần chạy `completed` cùng `kind` gần nhất, `null` khi chưa đủ 5 lần) |
| `PATCH` | `/lectures/{lecture_id}` | 0 | Sửa thông tin tiết dạy, đổi học liệu hoặc khoảng trang; nếu đã có dàn ý thì đánh dấu `outline_outdated` |
| `GET` | `/lectures/{lecture_id}/estimate` | 0 | Chi phí thực tế lúc này (gồm cả `0` hoặc `1` theo hạn mức miễn phí ngày còn lại), phí slide/hình/video, danh sách slide bị ảnh hưởng nếu cập nhật video, `max_deck_slides` và `image_generation_enabled`. Phí cập nhật tùy vào giọng: gửi `?voice=&speech_rate=` đang chọn, không gửi thì tính theo lựa chọn đang lưu |
| `POST` | `/lectures/{lecture_id}/outline` | 0 (hoặc 1*) | AI đề xuất dàn ý (*1 credit nếu vượt hạn mức miễn phí ngày) |
| `PUT` | `/lectures/{lecture_id}/outline` | 0 | Lưu dàn ý giáo viên đã sửa; chuyển `draft` sang `outline_ready`; nếu đã có slide thì bật `slides_outdated` |
| `POST` | `/lectures/{lecture_id}/slides` | 10 | Duyệt dàn ý và soạn slide. Không tạo hình AI; cất bộ cũ vào `deck_previous_json` |
| `POST` | `/lectures/{lecture_id}/quick-create` | 10 | Tạo nhanh: thu luôn 10 credit ngay từ đầu trên một lần chạy `slides` (tự đề xuất dàn ý rồi soạn slide liền mạch; lỗi chặng nào cũng hoàn đủ 10 credit) |
| `PATCH` | `/lectures/{lecture_id}/deck` | 0 | Lưu slide đã sửa (`200`, tối đa `MAX_DECK_SLIDES` slide). Chỉ khóa đúng các `slide_id` đang chạy `slide_rewrite`/`image`. Lần chạy `narration` thì khóa riêng `narration_script` |
| `POST` | `/lectures/{lecture_id}/deck/restore` | 0 | Đổi chỗ cả bộ slide hiện tại với `deck_previous_json` (trước lần chạy `slides` gần nhất). `409` khi đang chạy `slide_rewrite`, `image` hoặc `narration` |
| `POST` | `/lectures/{lecture_id}/slides/{slide_id}/rewrite` | 1 | AI soạn lại một slide; chỉ cất bản cũ của slide đó vào `previous_slide` trên chính slide đó |
| `POST` | `/lectures/{lecture_id}/slides/{slide_id}/restore` | 0 | Đổi chỗ nội dung của riêng một slide với `previous_slide` của nó (không ảnh hưởng các slide khác) |
| `POST` | `/lectures/{lecture_id}/images` | 2 mỗi hình | Tạo hình AI cho danh sách `slide_id`, kèm gợi ý đã sửa và `kind` (`scene` là hình đầy đủ, mặc định; `sticker` là hình tách nền); lưu hình vào kho chung của môn (`PR-PIPE-08`). Trả `409 not_ready` khi `IMAGE_GEN_ENABLED=false` |
| `PUT` | `/lectures/{lecture_id}/slides/{slide_id}/image` | 0 | Tải hình riêng tư của giáo viên hoặc gắn hình có sẵn theo ID, thay hình đang có (`PR-PIPE-08`, `PR-LIB-05`). Ảnh PNG, JPEG, WEBP, tối đa 10 MB; JPEG tối đa 65 triệu điểm ảnh, PNG và WEBP 40 triệu; quá mức thì `422` |
| `DELETE` | `/lectures/{lecture_id}/slides/{slide_id}/image` | 0 | Gỡ hình (hoặc hình vẽ `figure`) khỏi slide về lại khung chờ hình (`PR-PIPE-08`) |
| `PUT` | `/lectures/{lecture_id}/slides/{slide_id}/figure` | 0 | Sửa thông số hình khoa học và vẽ lại ngay, không qua lần chạy; đánh dấu lời đọc của slide đó cần xem lại. Thông số sai trả `422` kèm tên trường (`PR-PIPE-14`) |
| `GET` | `/lectures/{lecture_id}/slides/{slide_id}/sources` | 0 | Lấy các mục tài liệu gốc trong `source_section_ids` của slide (theo thứ tự tài liệu; không có nguồn hoặc đã xóa trả `[]`) |
| `POST` | `/lectures/{lecture_id}/runs/{job_id}/cancel` | 0 | Dừng lần chạy và hủy tiến trình dựng video tương ứng nếu có (`PR-FLOW-11`). Trả lần chạy kèm `refunded_credits` (tổng đã hoàn cho lần chạy đó) |
| `GET` | `/lectures/{lecture_id}/export.pptx` | 0 | Tải PowerPoint 16:9 kèm ghi chú đứng lớp; công thức Toán và hình TikZ xuất PNG sắc nét (công thức vẽ bằng mathtext, cú pháp không hỗ trợ như `\begin{cases}` thì hiện mã LaTeX dạng chữ); bài chưa có slide trả `409 not_ready`, thiếu file hình thì slide đó coi như chưa có hình (`PR-PIPE-07`) |
| `POST` | `/lectures/{lecture_id}/narration` | 0 (hoặc 1*) | AI viết lời đọc cho slide còn thiếu hoặc đã cũ (*1 credit nếu vượt hạn mức miễn phí ngày) |
| `POST` | `/lectures/{lecture_id}/narration/preview` | 0 (hoặc 1*) | Nghe thử lời đọc của một slide. Gửi `sentence` (đúng chữ một câu trong `sentences` của `narration/audio`) thì chỉ đọc câu đó, kèm `reread: true` để tạo giọng mới dù đã có; câu không còn trong lời đọc trả `409 sentence_not_found`. Không gửi `sentence` thì đọc các câu còn thiếu rồi nối thành cả slide. Gửi `trial: {term, reading}` thì chỉ đọc câu đầu tiên chứa từ đó với cách đọc chưa lưu, không gửi kèm `sentence`. Mỗi lần gọi phải đọc mới tính một lượt (nghe lại cùng `audio_hash` luôn 0 credit; *lượt đọc mới vượt hạn mức ngày thu 1 credit) |
| `GET` | `/lectures/{lecture_id}/narration/audio` | 0 | Tra danh sách giọng đọc đã lưu cho từng slide theo `?voice=&speech_rate=` và danh sách cách đọc hiện tại (không gọi TTS, không ghi dữ liệu). Trả `scenes` đúng thứ tự slide (gồm cả slide ẩn): mỗi mục gồm `slide_id`, `audio_url`, `duration_sec`, `captions` (`null` khi chưa có lời đọc hoặc chưa có giọng khớp), và `sentences`: từng câu theo thứ tự với `text`, `audio_url`, `start`, `end` (đoạn cần phát trong file, `null` khi câu chưa có giọng); bài chưa có slide trả `409 not_ready` |
| `POST` | `/lectures/{lecture_id}/videos` | 15, hoặc phí xuất lại | Dựng video từ bản chụp slide hiện tại. `409` kèm danh sách slide nếu lời đọc thiếu hoặc cũ. |
| `GET` | `/lectures/{lecture_id}/video.mp4` | 0 | Tải video mới nhất: `307` sang URL có hạn |
| `PUT` / `DELETE` | `/lectures/{lecture_id}/share` | 0 | Bật hoặc tắt link chia sẻ video. Bật khi chưa có video trả `409 not_ready`; đang bật thì giữ link cũ, tắt rồi bật lại thì ra link mới |
| `POST` | `/lectures/{lecture_id}/duplicate` | 0 | Nhân bản thông tin, dàn ý, slide và file hình thành bài mới (`201`); không chép âm thanh, video, lần chạy, link chia sẻ. Mất file hình thì slide đó về khung chờ |
| `DELETE` | `/lectures/{lecture_id}` | 0 | Xóa bài cùng các lần chạy (`204`), rồi dọn hình, lời đọc và video. Đang có lần chạy, hoặc bài hay bản sao của nó đang được cập nhật, thì `409 run_active`. Chỉ chủ bài xóa được, link chia sẻ thành `404`; sổ cái credit giữ nguyên, lượt miễn phí đã dùng trong ngày không được trả lại (`PR-PIPE-09`) |
| `GET` | `/lectures/{lecture_id}/stream` | 0 | Luồng **SSE** của lần chạy đang hoạt động (nhận JWT qua header hoặc `?token=`) |

**Dành cho học sinh, không cần đăng nhập:**

| Method | Đường dẫn | Chức năng |
| :--- | :--- | :--- |
| `GET` | `/share/{token}` | Tên bài, mục lục mốc thời gian các phần/slide (`chapters`) và URL video có hạn (trang xem tự gọi lại để gia hạn nếu hết hạn giữa lúc đang học). Link đã tắt trả `404`. Không trả nội dung chữ của slide, ghi chú hay thông tin giáo viên |

**Trạng thái trong code:** mọi đường dẫn ở mục 1.4, 1.5 và 1.6 đã chạy thật.

### 1.7. Kho Visual Element tái sử dụng (`/api/v1/elements`) — Lộ trình mở rộng (thẻ `PR-LIB-05` theo thiết kế tại [spec/04](04-subject-design-and-element-library.md))
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `GET` | `/elements` | Đã đăng nhập | Tìm kiếm / lọc kho Visual Element theo `subject_pack` (kèm kho dùng chung `shared`), `kind` (`sticker`, `character`, `scene`, `motif`) và từ khóa ngữ nghĩa `q`. Phân trang bằng `limit` (tối đa 50) và `offset`, trả `items` và `total` |
| `PATCH` | `/admin/elements/{element_id}` | Admin | Duyệt chuẩn (`status = verified`) hoặc ẩn hình kém chất lượng (`status = hidden`); sửa được `title` và `tags` |

Kho không có lệnh tạo hình riêng. Hình mới luôn được tạo qua `POST /lectures/{lecture_id}/images`, để mọi lần trừ credit đi chung một đường. API không trả `prompt_used` của người khác.

---

## 2. Ví dụ JSON (thiết kế mục tiêu)

**Tạo bài nháp** — `POST /api/v1/lectures`

```json
{
  "material_id": "a7b4f18e-52f9-4f7c-8f8a-2b74a22c9a11",
  "source_page_start": 84,
  "source_page_end": 88,
  "curriculum_item_id": null,
  "title": "Bài 12: Định luật II Newton",
  "grade_level": "Lớp 10",
  "duration_minutes": 45,
  "teaching_goals": "Học sinh vận dụng được công thức F = ma",
  "subject_pack": "stem_math_physics",
  "language": "vi",
  "include_images": true,
  "render_options": {
    "slide": {
      "theme_name": "modern_light",
      "target_slide_count": null,
      "detail_level": "balanced",
      "show_citations": true
    }
  }
}
```

**Lưu dàn ý** — `PUT /api/v1/lectures/{lecture_id}/outline`

```json
{
  "content_version": 3,
  "sections": [
    {
      "title": "Quan hệ giữa lực và gia tốc",
      "activity": "knowledge",
      "learning_goal": "Giải thích được vì sao lực gây ra gia tốc",
      "objectives": [],
      "minutes": 15,
      "slide_count": null,
      "source_section_ids": ["sec_02", "sec_03"]
    }
  ]
}
```

Quy tắc lưu bài (`PATCH` và `PUT .../outline`):
- Gửi kèm `content_version`; bản cũ nhận `409 version_conflict`, đang chạy `outline` hoặc `slides` nhận `409 content_locked`. Lưu thành công thì `content_version` tăng 1.
- `PATCH` chỉ đổi trường được gửi; `null` chỉ hợp lệ cho `material_id`, `curriculum_item_id`, `source_page_start`, `source_page_end`. Đổi `material_id` mà không gửi khoảng trang thì khoảng trang cũ bị xóa.
- `curriculum_item_id`: bài phải thuộc chương trình của mình hoặc công khai và đã duyệt (không thì `409 curriculum_unavailable`). Tên bài, lớp, yêu cầu cần đạt, thời lượng (`periods` × 45 phút, trong 5–240) và khoảng trang gợi ý từ `page_label` được chép vào những trường request không gửi. Gửi lại đúng mã đang gắn thì không kiểm tra lại; gửi `null` chỉ bỏ liên kết. Web đổi liên kết thì gửi kèm khoảng trang đang lưu, để trang không bị thay mà giáo viên không biết. Bài giảng trả thêm `curriculum_id` để web mở đúng chương trình; không còn quyền xem thì vẫn chỉ có mã này, `GET /curricula/{id}` trả `404`.
- Khoảng trang phải đủ hai đầu, nằm trong tài liệu có chia trang và không dài quá `OCR_MAX_PAGES` (sai thì `422`). Trang chưa đọc vẫn lưu được.
- `target_slide_count` và `slide_count` là `null` khi để AI soạn tới lúc đủ nội dung; có số thì soạn đúng số đó.
- `PUT .../outline`: tổng `slide_count` (phần để trống tính là 1) không quá `MAX_DECK_SLIDES`; mã `sec_XX` phải có trong phần tài liệu của bài.

**Dựng video** — `POST /api/v1/lectures/{lecture_id}/videos`

```json
{
  "voice": "vi-female-1",
  "speech_rate": 1.0,
  "resolution": "1080p",
  "animation_style": "smooth",
  "include_subtitles": true
}
```

Khi lưu slide, client chỉ gửi nội dung. Máy chủ **không nhận** `image_url` hay `audio_url` tùy ý từ client; hình được gắn bằng ID để worker không bị dùng làm công cụ tải địa chỉ nội bộ.

---

## 3. Các sự kiện trả về qua luồng SSE (`GET /api/v1/lectures/{lecture_id}/stream`)

Ngay khi trình duyệt mở kết nối `EventSource`, máy chủ gửi bản chụp trạng thái hiện tại (`snapshot`), sau đó đẩy tiếp các sự kiện của lần chạy đang hoạt động cho tới khi gặp `completed`, `failed` hoặc `cancelled` của chính lần chạy đó (sự kiện mang `job_id` khác, ví dụ của lần chạy vừa bị dừng, bị bỏ qua). Bài không có lần chạy nào thì luồng đóng ngay sau `snapshot`. Nguồn sự thật là cơ sở dữ liệu; SSE chỉ để cập nhật nhanh. Im lặng 15 giây thì máy chủ gửi dòng comment `: ping` để giữ kết nối. Lúc đó, và khi nhận sự kiện của lần chạy khác (tối đa 5 giây một lần), máy chủ kiểm tra cơ sở dữ liệu: nếu lần chạy đã kết thúc (sự kiện bị mất do Redis lỗi) thì gửi `snapshot` mới rồi đóng luồng.

| Tên sự kiện | Dữ liệu JSON (`data`) | Ý nghĩa |
| :--- | :--- | :--- |
| `snapshot` | Toàn bộ đối tượng bài giảng như `GET /lectures/{lecture_id}` | Đồng bộ lúc mở trang hoặc nối lại mạng |
| `plan_chunk` | `{"job_id": "...", "delta": "..."}` | Từng cụm chữ của dàn ý đang được viết ra |
| `agent_event` | `{"job_id": "...", "agent": "PedagogicalCritic", "action": "review_result", "detail": "...", "score": 9.2}` | Từng bước soạn và điểm kiểm tra chéo |
| `progress` | `{"job_id": "...", "kind": "image", "status": "generating_images", "progress": 52, "message": "..."}` | Phần trăm **của lần chạy này** và dòng mô tả. `status` là `queued` (chờ tự chạy lại sau lỗi tạm thời) hoặc `analyzing` (làm lại từ đầu) thì trình duyệt xóa chữ dàn ý và các bước đã nhận |
| `completed` | `{"job_id": "...", "kind": "slides", "status": "completed", "progress": 100}` | Lần chạy xong; trình duyệt tải lại bài giảng |
| `failed` | `{"job_id": "...", "kind": "video", "status": "failed", "error": "..."}` | Lần chạy lỗi, credit của lần chạy đã hoàn; nội dung bài giảng giữ nguyên |
| `cancelled` | `{"job_id": "...", "kind": "slides", "status": "cancelled", "refunded": 10}` | Giáo viên đã dừng; nội dung bài giảng giữ nguyên |

---

## 4. Các mã lỗi HTTP thường gặp

- `400 Bad Request`: Định dạng file chưa hỗ trợ, file rỗng hoặc số credit điều chỉnh bằng `0`.
- `401 Unauthorized`: Chưa gửi token, token hết hạn hoặc sai email/mật khẩu.
- `402 Payment Required`: Tài khoản không đủ credit cho cấu hình vừa chọn.
- `403 Forbidden`: Tài khoản bị khóa, gọi API `/admin` bằng tài khoản thường, hoặc chức năng tự đăng ký đang tắt.
- `404 Not Found`: Không tìm thấy tài liệu / bài giảng (hoặc ID đó thuộc về người dùng khác), hoặc link chia sẻ đã tắt.
- `409 Conflict`: Bài đang có lần chạy khác, `content_version` đã cũ, chưa đủ điều kiện cho bước tiếp theo (ví dụ dựng video khi còn slide thiếu lời đọc hoặc lời đọc đã cũ), tài liệu nguồn vẫn đang quét OCR nền (`processing`), bài trong chương trình không còn gắn được (`curriculum_unavailable`), xóa bài giảng đang chạy dở, hoặc xóa học liệu vẫn còn bài giảng tham chiếu.
- `413 Request Entity Too Large`: File tải lên nặng quá 25 MB.
- `422 Unprocessable Entity`: File không đọc ra được chữ nào, ảnh hoặc file Office bung ra quá lớn (giới hạn ở `spec/05` mục 1), tài liệu hoặc chương trình quá dài, hoặc JSON gửi lên thiếu trường bắt buộc.
- `429 Too Many Requests`: Gọi vượt ngưỡng giới hạn tần suất (`RateLimiter` — kèm header `Retry-After`). Mỗi phút: `/auth/login` 10 lần theo IP; đăng nhập trang `/admin` 10 lần theo IP (đếm riêng, trang chỉ hiện số giây phải chờ, không có header); `/packs/generate-draft` 8 lần theo user; `/share/{token}` 300 lần theo IP (cả trường dùng chung một IP); các lệnh chạy AI của bài giảng, nghe thử đoạn phải đọc mới và `POST /curricula` có file hoặc chữ dán dùng chung 10 lần theo user (nghe lại đoạn đã lưu không tính); `/materials/upload` và `/materials/{id}/pages` dùng chung 20 lần theo user. Redis lỗi thì đếm tạm trong bộ nhớ từng tiến trình.
- `501 Not Implemented`: Chức năng đã có trong khung nhưng chưa viết; nội dung lỗi ghi mã thẻ.
