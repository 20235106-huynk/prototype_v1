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

### 1.4. Tài liệu đầu vào (`/api/v1/materials`)
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `POST` | `/materials/upload` | Đã đăng nhập | Gửi `multipart/form-data` (`file` ≤ 25 MB: `.pdf`, `.docx`, `.pptx`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.md`, `.txt`) → đọc chữ, quét OCR và đánh mục lục `sec_XX` (PDF scan > 3 trang xử lý nền, thẻ `PR-PIPE-02`) |
| `GET` | `/materials` | Đã đăng nhập | Liệt kê các tài liệu đã tải lên của tài khoản |
| `GET` | `/materials/{material_id}` | Đã đăng nhập | Tra cứu chi tiết và trạng thái quét OCR nền `indexing_status` của tài liệu (thẻ `PR-PIPE-02`) |
| `DELETE` | `/materials/{material_id}` | Đã đăng nhập | Xóa tài liệu không còn bài giảng tham chiếu và dọn file gốc trên R2/MinIO (thẻ `PR-PIPE-09`) |

### 1.5. Bài giảng & Chỉnh sửa Slide (`/api/v1/lectures`)
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `POST` | `/lectures` | Đã đăng nhập | Tạo yêu cầu soạn bài giảng mới (trừ credit và đưa vào hàng đợi worker) → `202 Accepted` |
| `GET` | `/lectures` | Đã đăng nhập | Danh sách 50 bài giảng gần nhất |
| `GET` | `/lectures/{job_id}` | Đã đăng nhập | Xem chi tiết tiến trình, dàn ý, cấu trúc `deck_json`, nhật ký soạn và link file HTML5 / MP4 |
| `PATCH` | `/lectures/{job_id}/deck` | Đã đăng nhập | Lưu nội dung slide đã sửa trên web và chạy xuất lại Slide / Video (không gọi lại LLM) → `202 Accepted` |
| `GET` | `/lectures/{job_id}/stream` | Đã đăng nhập | Luồng **SSE** trả tiến độ và nội dung đang soạn theo thời gian thực (nhận JWT qua header hoặc `?token=`) |
| `GET` | `/lectures/{job_id}/export.pptx` | Đã đăng nhập | Tải bài giảng dưới dạng file PowerPoint `.pptx` Widescreen 16:9 kèm Speaker Notes (thẻ `PR-PIPE-07`) |
| `POST` | `/lectures/{job_id}/slides/{slide_number}/regenerate-image` | Đã đăng nhập | Vẽ lại hình minh họa riêng cho 1 slide (`2 credits`) hoặc gắn miễn phí `visual_element_id` từ kho (thẻ `PR-PIPE-08`, `PR-LIB-05`) |
| `DELETE` | `/lectures/{job_id}` | Đã đăng nhập | Xóa bài giảng đã kết thúc và dọn sạch thư mục media trên R2/MinIO, giữ nguyên sổ cái Credit (thẻ `PR-PIPE-09`) |

### 1.6. Kho Visual Element tái sử dụng (`/api/v1/elements`) — Lộ trình mở rộng (thẻ `PR-LIB-05` theo thiết kế tại [spec/04](04-subject-design-and-element-library.md))
| Method | Đường dẫn | Quyền | Chức năng |
| :--- | :--- | :---: | :--- |
| `GET` | `/elements` | Đã đăng nhập | Tìm kiếm / lọc kho Visual Element theo `subject_pack`, `kind` (`sticker`, `character`, `scene`) và từ khóa ngữ nghĩa `q` |
| `POST` | `/elements/generate` | Đã đăng nhập | Gọi Runpod `FLUX.1` sinh Visual Element mới theo phong cách môn học (+ tách nền PNG trong suốt), trừ `COST_IMAGE_PER_SLIDE` và lưu vào kho tái sử dụng |
| `PATCH` | `/admin/elements/{element_id}` | Admin | Duyệt chuẩn (`status = verified`) hoặc ẩn hình kém chất lượng (`status = hidden`) |

---

## 2. Ví dụ JSON gửi lên khi tạo bài giảng (`POST /api/v1/lectures`)

```json
{
  "material_id": "a7b4f18e-52f9-4f7c-8f8a-2b74a22c9a11",
  "title": "Bài 1: Cơ chế Self-Attention",
  "subject_pack": "computer_science",
  "output_mode": "video",
  "include_images": true,
  "language": "vi",
  "voice": "vi-female-1",
  "render_options": {
    "slide": {
      "theme_name": "academic_dark",
      "target_slide_count": 6,
      "detail_level": "balanced",
      "show_citations": true
    },
    "video": {
      "speech_rate": 1.0,
      "resolution": "1080p",
      "animation_style": "smooth",
      "include_subtitles": true
    }
  }
}
```

---

## 3. Các sự kiện trả về qua luồng SSE (`GET /api/v1/lectures/{job_id}/stream`)

Ngay khi trình duyệt mở kết nối `EventSource`, máy chủ gửi bản chụp trạng thái hiện tại (`snapshot`), sau đó đẩy tiếp các sự kiện phát sinh từ worker cho tới khi gặp `completed` hoặc `failed`:

| Tên sự kiện | Dữ liệu JSON (`data`) | Ý nghĩa |
| :--- | :--- | :--- |
| `snapshot` | Toàn bộ đối tượng `LectureJobResponse` | Đồng bộ trạng thái ngay lúc mới mở trang hoặc khi rớt mạng kết nối lại |
| `plan_chunk` | `{"job_id": "...", "delta": "..."}` | Từng cụm chữ Markdown của dàn ý đang được viết ra |
| `agent_event` | `{"job_id": "...", "agent": "PedagogicalCritic", "action": "review_result", "detail": "...", "score": 9.2}` | Ghi nhận từng bước lên dàn ý, soạn phần mới và điểm kiểm tra chéo |
| `progress` | `{"job_id": "...", "status": "generating_images", "progress": 52, "message": "..."}` | Cập nhật phần trăm thanh tiến độ và dòng mô tả trạng thái |
| `completed` | `{"job_id": "...", "status": "completed", "progress": 100, "slide_html_url": "...", "video_url": "..."}` | Đã xuất xong toàn bộ file — trình duyệt tải kết quả mới nhất và đóng kết nối SSE |
| `failed` | `{"job_id": "...", "status": "failed", "error": "..."}` | Có lỗi xảy ra (số credit đã được cộng trả lại) — trình duyệt báo lỗi và đóng kết nối |

---

## 4. Các mã lỗi HTTP thường gặp

- `400 Bad Request`: Định dạng file chưa hỗ trợ, file rỗng hoặc số credit điều chỉnh bằng `0`.
- `401 Unauthorized`: Chưa gửi token, token hết hạn hoặc sai email/mật khẩu.
- `402 Payment Required`: Tài khoản không đủ credit cho cấu hình vừa chọn.
- `403 Forbidden`: Tài khoản bị khóa, gọi API `/admin` bằng tài khoản thường, hoặc chức năng tự đăng ký đang tắt.
- `404 Not Found`: Không tìm thấy tài liệu / bài giảng (hoặc ID đó thuộc về người dùng khác).
- `409 Conflict`: Tài liệu nguồn vẫn đang quét OCR nền (`processing`), xóa bài giảng đang chạy dở, hoặc xóa học liệu vẫn còn bài giảng tham chiếu.
- `413 Request Entity Too Large`: File tải lên nặng quá 25 MB.
- `422 Unprocessable Entity`: File không đọc ra được chữ nào hoặc JSON gửi lên thiếu trường bắt buộc.
- `429 Too Many Requests`: Gọi vượt ngưỡng giới hạn tần suất (`RateLimiter` — kèm header `Retry-After`).
