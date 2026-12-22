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
| `GET` | `/packs` | Tùy chọn JWT | Trả danh sách 5 gói môn học có sẵn + gói công khai (+ các gói riêng của user nếu gửi kèm JWT) |
| `POST` | `/packs/generate-draft` | Đã đăng nhập | Nhờ LLM tự host gợi ý bản nháp `SubjectPackDraft` đầy đủ từ tên môn học, đối tượng học và vài dòng mô tả |
| `POST` | `/packs` | Đã đăng nhập | Lưu gói môn học tùy chỉnh vào bảng `subject_packs` (`201 Created`) |
| `PUT` | `/packs/{slug}` | Chủ sở hữu / Admin | Cập nhật nội dung gói môn học tùy chỉnh |
| `DELETE` | `/packs/{slug}` | Chủ sở hữu / Admin | Xóa gói môn học tùy chỉnh (không cho phép xóa 5 gói mặc định của hệ thống) |

### 1.4. Chương trình dạy do người dùng nạp (`/api/v1/curricula`) — Thiết kế mục tiêu (`PR-FLOW-12`)
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `GET` | `/curricula` | Đã đăng nhập | Chương trình của mình và các bản công khai |
| `POST` | `/curricula` | Đã đăng nhập | Tạo từ file (kèm khoảng trang), chữ dán vào, hoặc bảng rỗng để nhập tay. Có file hoặc chữ thì AI tách bảng chạy nền (`202`) |
| `GET` | `/curricula/{id}` | Chủ sở hữu / bản công khai | Trạng thái và danh sách bài kèm yêu cầu cần đạt |
| `PUT` | `/curricula/{id}` | Chủ sở hữu / Admin | Lưu bảng đã sửa; đặt `status = ready` khi giáo viên duyệt. Chỉ Admin đặt được `is_public` |
| `DELETE` | `/curricula/{id}` | Chủ sở hữu / Admin | Xóa chương trình; bài giảng đã tạo không bị ảnh hưởng |

### 1.5. Tài liệu đầu vào (`/api/v1/materials`)
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `POST` | `/materials/upload` | Đã đăng nhập | Gửi `multipart/form-data` (`file` ≤ 25 MB: `.pdf`, `.docx`, `.pptx`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.md`, `.txt`) → đọc chữ, quét OCR và đánh mục lục `sec_XX` (PDF scan > 3 trang xử lý nền, thẻ `PR-PIPE-02`). PDF dài hơn giới hạn chỉ trả `page_count`, chờ chọn khoảng trang (`PR-FLOW-10`) |
| `POST` | `/materials/{material_id}/pages` | Đã đăng nhập | Đọc thêm khoảng `page_start`–`page_end` (tối đa 30 trang); trang đã đọc không đọc lại (`PR-FLOW-10`) |
| `GET` | `/materials/{material_id}/pages/{page}/preview` | Đã đăng nhập | Ảnh nhỏ của một trang để xác nhận đúng khoảng (`PR-FLOW-10`) |
| `GET` | `/materials` | Đã đăng nhập | Liệt kê các tài liệu đã tải lên của tài khoản |
| `GET` | `/materials/{material_id}` | Đã đăng nhập | Tra cứu chi tiết và trạng thái quét OCR nền `indexing_status` của tài liệu (thẻ `PR-PIPE-02`) |
| `DELETE` | `/materials/{material_id}` | Đã đăng nhập | Xóa tài liệu không còn bài giảng tham chiếu và dọn file gốc trên R2/MinIO (thẻ `PR-PIPE-09`) |

### 1.6. Bài giảng theo từng bước (`/api/v1/lectures`) — Thiết kế mục tiêu
Thiết kế theo [11-user-flow.md](11-user-flow.md), làm ở các thẻ `PR-FLOW-*`. Mọi đường dẫn yêu cầu đăng nhập và quyền sở hữu bài giảng. Các lệnh chạy AI trả `202 Accepted` kèm `job` vừa tạo, và trả `409` nếu bài đang có lần chạy khác.

| Method | Đường dẫn | Credit | Chức năng |
| :--- | :--- | :---: | :--- |
| `POST` | `/lectures` | 0 | Tạo bài nháp (`201`), chưa chạy AI |
| `GET` | `/lectures` | 0 | Danh sách 50 bài gần nhất, kèm lần chạy đang hoạt động hoặc lần lỗi gần nhất |
| `GET` | `/lectures/{lecture_id}` | 0 | Thông tin bài, dàn ý, slide, lần chạy hiện tại, video mới nhất và cờ `video_outdated` |
| `PATCH` | `/lectures/{lecture_id}` | 0 | Sửa thông tin tiết dạy (tên, lớp, thời lượng, mục tiêu, môn...) |
| `GET` | `/lectures/{lecture_id}/estimate` | 0 | Chi phí dự kiến của slide, hình, video; danh sách slide bị ảnh hưởng và phí nếu cập nhật video |
| `POST` | `/lectures/{lecture_id}/outline` | 0 | AI đề xuất dàn ý (giới hạn số lần) |
| `PUT` | `/lectures/{lecture_id}/outline` | 0 | Lưu dàn ý giáo viên đã sửa |
| `POST` | `/lectures/{lecture_id}/slides` | 10 | Duyệt dàn ý và soạn slide. Không tạo hình AI |
| `POST` | `/lectures/{lecture_id}/quick-create` | 10 | Tạo nhanh: đề xuất dàn ý rồi soạn slide luôn. Kiểm tra số dư ngay, trừ khi bắt đầu soạn slide |
| `PATCH` | `/lectures/{lecture_id}/deck` | 0 | Lưu slide đã sửa (`200`). Không chạy xuất file |
| `POST` | `/lectures/{lecture_id}/deck/restore` | 0 | Đổi chỗ slide hiện tại với bản trước lần AI ghi đè gần nhất |
| `POST` | `/lectures/{lecture_id}/slides/{slide_id}/rewrite` | 1 (tạm) | AI soạn lại một slide |
| `POST` | `/lectures/{lecture_id}/images` | 2 mỗi hình | Tạo hình AI cho danh sách `slide_id`, kèm gợi ý đã sửa (`PR-PIPE-08`) |
| `PUT` | `/lectures/{lecture_id}/slides/{slide_id}/image` | 0 | Tải hình của giáo viên hoặc gắn hình có sẵn theo ID, thay hình đang có (`PR-PIPE-08`, `PR-LIB-05`) |
| `PUT` | `/lectures/{lecture_id}/slides/{slide_id}/figure` | 0 | Sửa thông số hình khoa học và vẽ lại ngay, không qua lần chạy. Kèm `content_version`; thông số sai trả `422` kèm tên trường (`PR-PIPE-14`) |
| `POST` | `/lectures/{lecture_id}/runs/{job_id}/cancel` | 0 | Dừng lần chạy (`PR-FLOW-11`) |
| `GET` | `/lectures/{lecture_id}/export.pptx` | 0 | Tải PowerPoint 16:9 kèm ghi chú đứng lớp (`PR-PIPE-07`) |
| `POST` | `/lectures/{lecture_id}/narration` | 0 | AI viết lời đọc cho slide còn thiếu hoặc đã cũ (giới hạn số lần viết toàn bài) |
| `POST` | `/lectures/{lecture_id}/narration/preview` | 0 | Nghe thử lời đọc của một slide (giới hạn số lần) |
| `POST` | `/lectures/{lecture_id}/videos` | 15, hoặc phí xuất lại | Dựng video từ bản chụp slide hiện tại. `409` kèm danh sách slide nếu lời đọc thiếu hoặc cũ |
| `GET` | `/lectures/{lecture_id}/video.mp4` | 0 | Tải video mới nhất qua URL có hạn (`PR-FLOW-08`) |
| `PUT` / `DELETE` | `/lectures/{lecture_id}/share` | 0 | Bật hoặc tắt link chia sẻ video |
| `POST` | `/lectures/{lecture_id}/duplicate` | 0 | Nhân bản thành bài mới (`201`) |
| `DELETE` | `/lectures/{lecture_id}` | 0 | Xóa bài không có lần chạy đang hoạt động, dọn media, giữ sổ cái Credit (`PR-PIPE-09`) |
| `GET` | `/lectures/{lecture_id}/stream` | 0 | Luồng **SSE** của lần chạy đang hoạt động (nhận JWT qua header hoặc `?token=`) |

**Dành cho học sinh, không cần đăng nhập:**

| Method | Đường dẫn | Chức năng |
| :--- | :--- | :--- |
| `GET` | `/share/{token}` | Tên bài và URL video có hạn ngắn. Link đã tắt trả `404`. Không trả slide, ghi chú hay thông tin giáo viên |

**Trạng thái trong code:** mọi đường dẫn ở mục 1.4, 1.5 và 1.6 đã khai báo đủ kiểu dữ liệu vào, ra. Đã chạy thật: `GET /lectures`, `GET /lectures/{lecture_id}`, `GET /materials` và `POST /materials/upload`. Phần còn lại trả `501` kèm mã thẻ cần làm.

### 1.7. Kho Visual Element tái sử dụng (`/api/v1/elements`) — Lộ trình mở rộng (thẻ `PR-LIB-05` theo thiết kế tại [spec/04](04-subject-design-and-element-library.md))
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `GET` | `/elements` | Đã đăng nhập | Tìm kiếm / lọc kho Visual Element theo `subject_pack`, `kind` (`sticker`, `character`, `scene`) và từ khóa ngữ nghĩa `q` |
| `PATCH` | `/admin/elements/{element_id}` | Admin | Duyệt chuẩn (`status = verified`) hoặc ẩn hình kém chất lượng (`status = hidden`) |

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
      "target_slide_count": 13,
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
      "minutes": 15,
      "slide_count": 5,
      "source_section_ids": ["sec_02", "sec_03"]
    }
  ]
}
```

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

Ngay khi trình duyệt mở kết nối `EventSource`, máy chủ gửi bản chụp trạng thái hiện tại (`snapshot`), sau đó đẩy tiếp các sự kiện của lần chạy đang hoạt động cho tới khi gặp `completed`, `failed` hoặc `cancelled`. Bài không có lần chạy nào thì luồng đóng ngay sau `snapshot`. Nguồn sự thật là cơ sở dữ liệu; SSE chỉ để cập nhật nhanh.

| Tên sự kiện | Dữ liệu JSON (`data`) | Ý nghĩa |
| :--- | :--- | :--- |
| `snapshot` | Toàn bộ đối tượng bài giảng như `GET /lectures/{lecture_id}` | Đồng bộ lúc mở trang hoặc nối lại mạng |
| `plan_chunk` | `{"job_id": "...", "delta": "..."}` | Từng cụm chữ của dàn ý đang được viết ra |
| `agent_event` | `{"job_id": "...", "agent": "PedagogicalCritic", "action": "review_result", "detail": "...", "score": 9.2}` | Từng bước soạn và điểm kiểm tra chéo |
| `progress` | `{"job_id": "...", "kind": "slides", "status": "generating_images", "progress": 52, "message": "..."}` | Phần trăm **của lần chạy này** và dòng mô tả |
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
- `409 Conflict`: Bài đang có lần chạy khác, `content_version` đã cũ, chưa đủ điều kiện cho bước tiếp theo (ví dụ dựng video khi còn slide thiếu lời đọc hoặc lời đọc đã cũ), tài liệu nguồn vẫn đang quét OCR nền (`processing`), xóa bài giảng đang chạy dở, hoặc xóa học liệu vẫn còn bài giảng tham chiếu.
- `413 Request Entity Too Large`: File tải lên nặng quá 25 MB.
- `422 Unprocessable Entity`: File không đọc ra được chữ nào hoặc JSON gửi lên thiếu trường bắt buộc.
- `429 Too Many Requests`: Gọi vượt ngưỡng giới hạn tần suất (`RateLimiter` — kèm header `Retry-After`).
- `501 Not Implemented`: Chức năng đã có trong khung nhưng chưa viết; nội dung lỗi ghi mã thẻ.
