# 02. Thiết Kế Cơ Sở Dữ Liệu, Xác Thực & Tính Phí Credit

## 1. Sơ đồ các bảng trong PostgreSQL

Dự án dùng một instance PostgreSQL 16 duy nhất (image `pgvector/pgvector:pg16`) để lưu cả dữ liệu tài khoản, giao dịch credit lẫn các đoạn văn bản kèm vector tìm kiếm.

```mermaid
erDiagram
    USERS ||--o{ LEARNING_MATERIALS : "tải lên"
    USERS ||--o{ LECTURE_JOBS : "tạo"
    USERS ||--o{ CREDIT_TRANSACTIONS : "sở hữu"
    USERS ||--o{ SUBJECT_PACKS : "tự thiết kế"
    USERS ||--o{ VISUAL_ELEMENTS : "kích hoạt tạo"
    LEARNING_MATERIALS ||--o{ MATERIAL_SECTIONS : "chia thành"
    LEARNING_MATERIALS ||--o{ LECTURE_JOBS : "làm nguồn cho"
    LECTURE_JOBS ||--o{ CREDIT_TRANSACTIONS : "trừ hoặc hoàn phí"

    USERS {
        uuid id PK
        string email UK
        string full_name
        string hashed_password
        enum role "user | admin"
        boolean is_active
        int credit_balance
        timestamptz created_at
        timestamptz updated_at
    }

    CREDIT_TRANSACTIONS {
        uuid id PK
        uuid user_id FK
        uuid lecture_job_id FK "nullable"
        int amount "+cấp/hoàn, -trừ phí"
        int balance_after
        enum tx_type "admin_grant | admin_deduct | job_charge | job_refund"
        string description
        uuid created_by_id FK "nullable"
        timestamptz created_at
    }

    LEARNING_MATERIALS {
        uuid id PK
        uuid user_id FK
        string filename
        string content_type
        int file_size
        string storage_key
        text extracted_text
        int char_count
        int page_count
        boolean ocr_used
        jsonb sections_json
        timestamptz created_at
    }

    MATERIAL_SECTIONS {
        uuid id PK
        uuid material_id FK
        string section_code "sec_01..sec_N"
        int section_index
        string heading
        string page_label "Page 3 | Slide 5"
        text summary
        jsonb key_concepts
        text content
        int char_count
        vector_1024 embedding "nullable"
        timestamptz created_at
    }

    SUBJECT_PACKS {
        uuid id PK
        uuid user_id FK "nullable (admin/shared)"
        string slug UK "custom-ten-mon-xxxxxx"
        string name
        string description
        string pedagogical_framework
        jsonb competency_standards
        text slide_blueprint_rules
        text teacher_style_guidelines
        jsonb preferred_layouts
        jsonb preferred_elements
        text visual_style_prompt
        string background_motif
        jsonb critic_rubric
        string default_theme_name
        boolean is_public
        timestamptz created_at
        timestamptz updated_at
    }

    VISUAL_ELEMENTS {
        uuid id PK
        string subject_pack "pack_id | shared"
        enum kind "sticker | character | scene | motif"
        string concept_key
        string title
        jsonb tags
        text prompt_used
        string storage_key
        int width
        int height
        boolean has_alpha "PNG tách nền RGBA"
        vector_1024 embedding "nullable"
        int usage_count
        enum status "auto | verified | hidden"
        boolean is_public
        uuid created_by_id FK "nullable"
        timestamptz created_at
        timestamptz updated_at
    }

    LECTURE_JOBS {
        uuid id PK
        uuid user_id FK
        uuid material_id FK
        string title
        string subject_pack
        enum output_mode "slides | video"
        boolean include_images
        string language
        string voice
        enum status "queued..completed | failed"
        int progress "0..100"
        int credit_cost
        text lesson_plan_md
        jsonb deck_json
        jsonb render_options
        jsonb agent_trace
        string slide_html_key
        jsonb slide_image_keys
        string video_key
        text error_message
        timestamptz created_at
        timestamptz updated_at
    }
```

---

## 2. Vai trò từng bảng trong code

- **`users`** ([domains/auth/models.py](../apps/api/app/domains/auth/models.py)): Lưu thông tin đăng nhập (mật khẩu băm bằng Argon2), quyền `user`/`admin` và số dư `credit_balance` hiện tại.
- **`credit_transactions`** ([domains/credits/models.py](../apps/api/app/domains/credits/models.py)): Sổ cái chỉ ghi thêm (append-only), không cho sửa hoặc xóa trong trang `/admin`. Mỗi lần cộng hay trừ credit đều lưu lại biến động `amount` và số dư ngay sau đó (`balance_after`) để dễ tra soát.
- **`learning_materials` & `material_sections`** ([domains/materials/models.py](../apps/api/app/domains/materials/models.py)): Bảng cha giữ đường dẫn tới file gốc trên R2/MinIO và toàn bộ văn bản đã làm sạch; bảng con lưu từng mục `sec_01`, `sec_02`... kèm tóm tắt ngắn, từ khóa và cột `Vector(1024)`. Một tài liệu tải lên một lần có thể dùng để tạo nhiều bài giảng khác nhau mà không phải đọc hay quét OCR lại.
- **`subject_packs`** ([domains/lectures/models.py](../apps/api/app/domains/lectures/models.py)): Lưu các gói môn học do giáo viên tự tạo với sự hỗ trợ của LLM tự host (`CustomSubjectPack`). Các trường mở rộng `preferred_elements`, `visual_style_prompt`, `background_motif` thuộc lộ trình Design System theo môn (thẻ `PR-DS-02`). Mặc định gói tự tạo chỉ hiển thị cho chính người tạo (`is_public = false`); riêng Admin có thể bật `is_public = true` để chia sẻ gói môn học đó cho toàn hệ thống bên cạnh 5 gói có sẵn trong code.
- **`visual_elements`** *(lộ trình mở rộng, thẻ `PR-LIB-02` — xem [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md))*: Kho lưu trữ các hình minh họa/sticker không chữ (ưu tiên PNG tách nền trong suốt) đã được sinh bởi `FLUX.1-schnell` trên Runpod, kèm vector ngữ nghĩa `Vector(1024)` để tìm kiếm và tái sử dụng xuyên suốt các bài giảng cùng môn học.
- **`lecture_jobs`** ([domains/lectures/models.py](../apps/api/app/domains/lectures/models.py)): Lưu toàn bộ tiến trình và kết quả của một bài giảng, từ mã môn học (`subject_pack` trỏ tới gói có sẵn hoặc `slug` của gói tự tạo), cấu hình người dùng chọn (`render_options`), dàn ý (`lesson_plan_md`), cấu trúc các slide (`deck_json`), nhật ký các bước soạn (`agent_trace`) cho đến đường dẫn file HTML5 và MP4.

---

## 3. Đăng nhập & Quản lý người dùng

- Hệ thống dùng **JWT** gồm `access_token` (60 phút) và `refresh_token` (14 ngày).
- Vì `EventSource` mặc định của trình duyệt không gắn được header `Authorization`, riêng API lắng nghe tiến độ SSE (`GET /api/v1/lectures/{id}/stream`) hỗ trợ nhận token qua query `?token=<jwt>` (xử lý tại [domains/auth/deps.py](../apps/api/app/domains/auth/deps.py)).
- Để tránh bị người lạ chạy tốn tiền GPU khi chưa gắn cổng thanh toán, mặc định `ALLOW_PUBLIC_REGISTRATION=false`. Admin tạo tài khoản và cấp credit qua trang web `/admin`, qua API `/api/v1/admin/*`, hoặc bằng lệnh `python -m app.cli`.

---

## 4. Cách tính phí, chống trừ nhầm & hoàn tiền

Logic tính phí nằm tại [domains/credits/service.py](../apps/api/app/domains/credits/service.py) và khớp với hàm tính nhẩm trên giao diện web:

1. **Khi tạo bài giảng mới**:
   - Phí cơ bản: **10 credits** nếu chỉ tạo bộ Slide (`COST_SLIDE_GENERATION`), hoặc **25 credits** nếu tạo cả Video (`COST_VIDEO_GENERATION`).
   - Nếu bật tạo hình minh họa: cộng thêm `2 credits × số hình ước tính` (khoảng một nửa số slide mục tiêu, mặc định 6 slide tương ứng 3 hình = `+6 credits`).
2. **Khi sửa lại nội dung trong khung Studio (`PATCH /lectures/{id}/deck`)**:
   - Sửa chữ, công thức, lời đọc, đổi màu slide hoặc **đổi hình từ Kho Visual Element có sẵn** rồi bấm cập nhật ở cùng định dạng: **miễn phí (0 credit)** để giáo viên thoải mái trau chuốt bài dạy.
   - Bấm **Vẽ Element mới bằng AI** cho một slide cụ thể: thu `COST_IMAGE_PER_SLIDE` (**2 credits**), hình mới sinh ra được lưu bổ sung vào bảng `visual_elements` để tái sử dụng cho các bài sau.
   - Nếu ban đầu chỉ tạo bản **Slide** (10 credits) rồi sau đó đổi sang xuất thêm **Video** (25 credits): hệ thống chỉ thu đúng phần chênh lệch **+15 credits**.
3. **An toàn khi trừ và hoàn tiền**:
   - Mọi thao tác đổi số dư đều chạy `SELECT ... FOR UPDATE` khóa dòng user đó trong PostgreSQL trước khi cộng/trừ. Nếu hai tab bấm tạo bài cùng lúc khi chỉ còn đủ tiền cho 1 bài, yêu cầu thứ hai sẽ nhận mã `402 Payment Required` ngay lập tức và không đẩy job thừa sang Redis.
   - Nếu worker gặp bất kỳ lỗi nào trong lúc xử lý (mạng chập chờn, Runpod lỗi, thiếu file...), khối `except` trong [workers/lecture_jobs.py](../apps/api/app/workers/lecture_jobs.py) tự động cộng trả lại toàn bộ `credit_cost` của job đó cho người dùng kèm bản ghi `job_refund`.
