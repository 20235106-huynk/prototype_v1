# 02. Thiết Kế Cơ Sở Dữ Liệu, Xác Thực & Tính Phí Credit

> Bảng `lectures`, các cột mới của `lecture_jobs` và cách tính phí theo từng bước theo [11-user-flow.md](11-user-flow.md). Các bảng của luồng này **đã có** (từ migration `0003`), phần trừ và hoàn tiền theo từng lần chạy cũng đã chạy. Sơ đồ dưới gồm cả cột và bảng chưa làm của các thẻ mở rộng (`PR-LIB-02`); số thứ tự migration nằm ở [10-implementation-tasks.md](10-implementation-tasks.md).

## 1. Sơ đồ các bảng trong PostgreSQL

Dự án dùng một instance PostgreSQL 16 duy nhất (image `pgvector/pgvector:pg16`) để lưu cả dữ liệu tài khoản, giao dịch credit lẫn các đoạn văn bản kèm vector tìm kiếm.

```mermaid
erDiagram
    USERS ||--o{ LEARNING_MATERIALS : "tải lên"
    USERS ||--o{ LECTURES : "soạn"
    USERS ||--o{ LECTURE_JOBS : "khởi chạy"
    USERS ||--o{ CREDIT_TRANSACTIONS : "sở hữu"
    USERS ||--o{ SUBJECT_PACKS : "tự thiết kế"
    USERS ||--o{ VISUAL_ELEMENTS : "kích hoạt tạo"
    LEARNING_MATERIALS ||--o{ MATERIAL_SECTIONS : "chia thành"
    LEARNING_MATERIALS ||--o{ MATERIAL_IMAGES : "chứa hình"
    LEARNING_MATERIALS |o--o{ LECTURES : "làm nguồn cho"
    LECTURES ||--o{ LECTURE_JOBS : "có các lần chạy"
    USERS ||--o{ CURRICULA : "nạp chương trình"
    CURRICULA ||--o{ CURRICULUM_ITEMS : "gồm các bài"
    CURRICULUM_ITEMS |o--o{ LECTURES : "điền sẵn cho"
    LECTURES ||--o{ LECTURES : "nhân bản thành"
    LECTURE_JOBS ||--o{ CREDIT_TRANSACTIONS : "trừ hoặc hoàn phí"

    USERS {
        uuid id PK
        string email UK
        string full_name
        string hashed_password
        enum role "user | admin"
        boolean is_active
        int credit_balance
        int daily_preview_count "số lượt nghe thử mới trong ngày"
        date preview_quota_date "nullable, ngày UTC của bộ đếm nghe thử"
        int daily_extraction_count "số lượt tách bảng chương trình trong ngày"
        date extraction_quota_date "nullable, ngày UTC của bộ đếm tách bảng"
        int deleted_outline_runs "lượt dàn ý trong ngày của các bài đã xóa"
        int deleted_narration_runs "lượt lời đọc trong ngày của các bài đã xóa"
        date deleted_runs_date "nullable, ngày UTC của hai bộ đếm trên"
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
        string idempotency_key UK "nullable, chống hoàn trùng"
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
        jsonb pages_read "các khoảng trang đã đọc"
        boolean ocr_used
        jsonb sections_json
        enum indexing_status "ready | processing | failed"
        text indexing_error "nullable"
        uuid indexing_run_id "nullable, lần đọc nền gần nhất"
        jsonb indexing_request "nullable, khoảng trang và các trang phải OCR"
        timestamptz indexing_started_at "nullable, trống là worker chưa nhận"
        timestamptz indexing_updated_at "nullable, để thu hồi lần đọc bị treo"
        jsonb ocr_draft "trang đã OCR của lần đọc chưa xong"
        timestamptz created_at
    }

    MATERIAL_SECTIONS {
        uuid id PK
        uuid material_id FK
        string section_code "sec_01..sec_N"
        int section_index
        string heading
        string page_label "Page 3 | Slide 5"
        int page_start "nullable"
        int page_end "nullable"
        text summary
        jsonb key_concepts
        text content
        int char_count
        vector_1024 embedding "nullable"
        timestamptz created_at
    }

    MATERIAL_IMAGES {
        uuid id PK
        uuid material_id FK
        string section_code "sec_XX gần hình nhất"
        string page_label
        string storage_key
        int width
        int height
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
        jsonb standards_json "khung tiết, đầu vào, đầu ra"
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

    CURRICULA {
        uuid id PK
        uuid user_id FK
        string name
        string subject_name
        string grade_level
        string storage_key "nullable, file gốc"
        enum status "extracting | draft | ready | failed"
        timestamptz extraction_started_at "nullable, lúc worker bắt đầu tách bảng"
        jsonb lesson_structure "nullable, nếu chương trình có quy định"
        text error_message
        boolean is_public
        timestamptz created_at
        timestamptz updated_at
    }

    CURRICULUM_ITEMS {
        uuid id PK
        uuid curriculum_id FK
        int item_index
        string topic
        string lesson_title
        int periods "số tiết, nullable"
        jsonb objectives "yêu cầu cần đạt"
        string page_label "nullable"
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

    LECTURES {
        uuid id PK
        uuid user_id FK
        uuid material_id FK "nullable ở bản nháp sớm"
        int source_page_start "nullable"
        int source_page_end "nullable"
        uuid curriculum_item_id FK "nullable, ON DELETE SET NULL"
        uuid source_lecture_id FK "nullable, bài được nhân bản"
        string title
        string grade_level "lớp / đối tượng"
        int duration_minutes
        text teaching_goals
        jsonb objectives "chép từ chương trình lúc tạo bài"
        string subject_pack
        string language
        boolean include_images
        enum status "draft | outline_ready | slides_ready"
        jsonb outline_json
        string outline_source_hash "nullable, để biết dàn ý đã cũ"
        jsonb deck_json "mỗi slide giữ previous_slide riêng"
        string slides_source_hash "nullable, để biết bộ slide đã cũ"
        jsonb deck_previous_json "nullable, khôi phục cả bộ slide"
        jsonb render_options
        int content_version "tăng mỗi lần lưu"
        string share_token UK "nullable, null = đã tắt link"
        timestamptz created_at
        timestamptz updated_at
    }

    LECTURE_JOBS {
        uuid id PK
        uuid lecture_id FK
        uuid user_id FK
        enum kind "outline | slides | slide_rewrite | image | narration | video"
        enum status "queued..completed | failed | cancelled"
        int progress "0..100"
        int credit_cost "chỉ của lần chạy này"
        jsonb target_slide_ids "nullable, cho slide_rewrite, image, narration"
        jsonb run_input "nullable, đầu vào riêng của lần chạy và phần đã làm xong"
        jsonb deck_snapshot "nullable, bản chụp slide để dựng video, hoặc bản nháp của lần chạy slides"
        string input_hash "nullable, để biết video đã cũ"
        string voice "nullable, chỉ dùng cho video"
        jsonb render_options
        jsonb agent_trace
        string video_key "nullable"
        jsonb video_chapters "nullable, mốc thời gian từng phần/slide"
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
- **`subject_packs`** ([domains/lectures/models.py](../apps/api/app/domains/lectures/models.py)): Lưu các gói môn học do giáo viên tự tạo hoặc tùy chỉnh từ gói gốc (`CustomSubjectPack`). Ba trường thiết kế `preferred_elements`, `visual_style_prompt`, `background_motif` xem [04](04-subject-design-and-element-library.md) mục 4.2. Mặc định gói tự tạo chỉ hiển thị cho chính người tạo (`is_public = false`); riêng Admin có thể chia sẻ gói cho toàn hệ thống bên cạnh **7 gói mặc định** có sẵn trong code. Gói của Admin thì bật thẳng `is_public = true`; gói của giáo viên thì tạo một bản sao công khai (`slug` đổi đầu `custom-` thành `public-`, nên mỗi gói gốc chỉ có một bản sao), gói gốc giữ nguyên.
- **`visual_elements`** *(lộ trình mở rộng, thẻ `PR-LIB-02` — xem [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md))*: Kho lưu trữ các hình minh họa/sticker không chữ (ưu tiên PNG tách nền trong suốt) đã được sinh bởi `FLUX.2-klein-4B` trên Runpod, kèm vector ngữ nghĩa `Vector(1024)` để tìm kiếm và tái sử dụng xuyên suốt các bài giảng cùng môn học.
- **`material_images`** *(thẻ `PR-PIPE-10`)*: Hình gốc lấy ra từ PDF, DOCX và PPTX, gắn với mục `sec_XX` gần nhất để ưu tiên dùng trên slide trước khi vẽ hình AI.
- **`curricula` & `curriculum_items`** *(thẻ `PR-FLOW-12`)*: Chương trình dạy do người dùng nạp, mỗi dòng là một bài kèm yêu cầu cần đạt. Riêng tư theo mặc định; chỉ bản `ready` mới dùng để tạo bài. Bài giảng chép dữ liệu sang `objectives` nên không phụ thuộc bản gốc.
- **`lectures`** *(thẻ `PR-FLOW-01`)*: Bài giảng của giáo viên, giữ toàn bộ nội dung: thông tin tiết dạy, môn học (`subject_pack` trỏ tới gói có sẵn hoặc `slug` của gói tự tạo), dàn ý (`outline_json`), slide (`deck_json`) và link chia sẻ. Không có trạng thái lỗi.
- **`lecture_jobs`** ([domains/lectures/models.py](../apps/api/app/domains/lectures/models.py)): Một **lần chạy** của AI cho một bài giảng, giữ tiến độ, chi phí, nhật ký (`agent_trace`), lỗi và file MP4 nếu là lần dựng video. Chỉ mục duy nhất trên `lecture_id` với điều kiện `status NOT IN ('completed', 'failed', 'cancelled')` bảo đảm mỗi bài chỉ có một lần chạy đang hoạt động.

---

## 3. Đăng nhập & Quản lý người dùng

- Hệ thống dùng **JWT** gồm `access_token` (60 phút) và `refresh_token` (14 ngày).
- Mỗi tài khoản giữ cột `session_version` (mặc định `0`). Cả `access_token`, `refresh_token` (claim `ver`) và cookie phiên `/admin` (`session_version`) đều mang số này; khi đổi mật khẩu hoặc gọi `POST /api/v1/auth/logout-all`, `session_version` tăng lên nên mọi token và phiên `/admin` cũ đều bị từ chối (`401` hoặc chuyển về trang đăng nhập `/admin/login`). Token cấp trước khi có trường `ver` được coi là `ver = 0` và vẫn dùng được cho đến khi người dùng đổi mật khẩu hoặc đăng xuất mọi thiết bị.
- Vì `EventSource` mặc định của trình duyệt không gắn được header `Authorization`, riêng API lắng nghe tiến độ SSE (`GET /api/v1/lectures/{id}/stream`) hỗ trợ nhận token qua query `?token=<jwt>` (xử lý tại [domains/auth/deps.py](../apps/api/app/domains/auth/deps.py)).
- Để tránh bị người lạ chạy tốn tiền GPU khi chưa gắn cổng thanh toán, mặc định `ALLOW_PUBLIC_REGISTRATION=false`. Admin tạo tài khoản và cấp credit qua trang web `/admin`, qua API `/api/v1/admin/*`, hoặc bằng lệnh `python -m app.cli`.

---

## 4. Cách tính phí, chống trừ nhầm & hoàn tiền

Logic tính phí nằm tại [domains/credits/service.py](../apps/api/app/domains/credits/service.py). Phí thu **theo từng lần chạy**, ngay trước khi lần chạy đó bắt đầu (bảng đầy đủ ở [11-user-flow.md](11-user-flow.md), mục 5; các mức còn tạm ở mục 8):

1. **Khi chuẩn bị và soạn bài**:
   - Tải học liệu (kể cả gộp nhiều ảnh chụp trang sách): **0 credit**.
   - AI tách bảng chương trình dạy và AI đề xuất dàn ý (`outline`): **0 credit** trong hạn mức miễn phí mỗi ngày của tài khoản (`user_id`, cách đếm lượt ở cuối mục này); vượt hạn mức ngày vẫn chạy tiếp được với **1 credit/lần** (`COST_OVER_QUOTA_RUN`). Sửa dàn ý luôn miễn phí không giới hạn.
   - Soạn slide (`slides` hoặc **Tạo nhanh**): **10 credits** (`COST_SLIDE_GENERATION`), thu ngay khi giáo viên duyệt dàn ý hoặc xác nhận "Tạo nhanh" (Tạo nhanh chạy liền dàn ý + slide trong cùng một lần chạy `slides` nên không bị đứt gãy số dư giữa chừng).
   - Lần chạy này **không tạo hình AI**. Chỗ thiếu hình để khung chờ, không thu tiền.
2. **Khi sửa và dùng**:
   - Lưu slide (`PATCH /lectures/{id}/deck`), khôi phục (cả bộ hoặc riêng một slide), trình chiếu, tải PowerPoint, nhân bản, **vẽ hoặc sửa hình khoa học từ thông số**, **gỡ hình**, hoặc **đổi hình từ tài liệu gốc / Kho Visual Element**: **miễn phí (0 credit)**. Lưu slide không kéo theo việc xuất file.
   - AI soạn lại một slide: **1 credit** (`COST_SLIDE_REWRITE`), là lần chạy `slide_rewrite` (chỉ cất bản cũ vào `previous_slide` của slide đó, không ghi đè `deck_previous_json`).
   - Bấm **Tạo bằng AI** ở một hoặc nhiều khung chờ hình: lần chạy `image`, thu `COST_IMAGE_PER_SLIDE` (**2 credits**) mỗi hình; hình nào lỗi thì hoàn hình đó. Hình mới sinh ra được lưu bổ sung vào bảng `visual_elements` (`is_public = true`, không lộ prompt hay người tạo) để tái sử dụng cho các bài sau, và điều này được báo rõ trước khi giáo viên bấm tạo.
   - Viết lời đọc (`narration`) và nghe thử mới (`narration/preview`, không tính câu hoặc đoạn đã có cùng `audio_hash`; một lần bấm là một lượt dù đọc một câu hay cả slide): **0 credit** trong hạn mức miễn phí mỗi ngày của tài khoản; vượt hạn mức ngày vẫn dùng tiếp được với **1 credit/lần** (`COST_OVER_QUOTA_RUN`). Nhờ tính theo tài khoản mỗi ngày thay vì gắn theo bài, việc nhân bản bài giảng (0 credit) không làm reset hạn mức miễn phí.
   - Dựng **video lần đầu**: **15 credits** (`COST_VIDEO_EXPORT`). Tổng một bài có video là 25 credits, cộng tiền các hình AI giáo viên đã bấm tạo.
   - **Cập nhật video**: **2 credits + 1 credit mỗi slide phải đọc lại giọng, tối đa 15**. So với video thành công gần nhất, không phụ thuộc âm thanh nghe thử đã có hay chưa. Giọng đọc của slide không đổi được dùng lại (`PR-PIPE-05`).
3. **An toàn khi trừ và hoàn tiền**:
   - Mọi thao tác đổi số dư đều chạy `SELECT ... FOR UPDATE` khóa dòng user đó trong PostgreSQL trước khi cộng/trừ. Nếu hai tab bấm tạo bài cùng lúc khi chỉ còn đủ tiền cho 1 bài, yêu cầu thứ hai sẽ nhận mã `402 Payment Required` ngay lập tức và không đẩy job thừa sang Redis.
   - Nếu một lần chạy lỗi do hệ thống (mạng chập chờn, Runpod lỗi, quá thời gian...) thì được hoàn tiền; riêng lỗi tạm thời thì tự chạy lại một lần trước, không trừ thêm, vẫn lỗi mới hoàn ([11](11-user-flow.md), mục 4.2). Worker hoàn đúng `credit_cost` **của lần chạy đó** kèm bản ghi `job_refund`, tối đa một lần nhờ khóa `job_fail_refund:{job_id}` (`PR-CORE-02`). Lượt tách chương trình vượt hạn mức ngày cũng được hoàn một lần như vậy (khóa `curriculum_refund:{curriculum_id}`). Nghe thử chỉ thu sau khi đọc xong nên lỗi thì không có gì để hoàn.
   - Giáo viên bấm **Dừng**: còn nằm trong hàng đợi hoặc đang chờ tự chạy lại (`queued`), hoặc lần chạy `video` chưa phát sinh đọc giọng mới và vẫn đang xếp hàng chờ tới lượt ở `renderer`, thì hoàn đủ; đã bắt đầu xử lý thì không hoàn (`PR-FLOW-11`). Xóa chương trình đang tách bảng cũng theo quy tắc này: còn trong hàng đợi thì hoàn credit và trả lại lượt miễn phí, đã bắt đầu tách thì không.
   - Worker chết giữa chừng thì cron `reap_stale_jobs` thu hồi lần chạy và hoàn tiền (`PR-CORE-05`).
   - Yêu cầu chạy AI thứ hai trên cùng một bài khi đang có lần chạy hoạt động nhận `409 Conflict` và không bị trừ tiền.

### Biến cấu hình

Mức phí và hạn mức nào cũng đặt trong `core/config.py` và `.env.example`, để đổi giá không phải sửa logic. Phía web không tự tính tiền mà hỏi `GET /lectures/{id}/estimate`.

| Biến | Giá trị | Thẻ |
| :--- | :---: | :--- |
| `COST_SLIDE_GENERATION` | 10 | đã có |
| `COST_IMAGE_PER_SLIDE` | 2 | đã có |
| `COST_VIDEO_EXPORT` | 15 | `PR-FLOW-02` |
| `COST_SLIDE_REWRITE` | 1 | `PR-FLOW-05` |
| `COST_OVER_QUOTA_RUN` | 1 | `PR-FLOW-02` |
| `COST_VIDEO_UPDATE_BASE` / `COST_VIDEO_UPDATE_PER_SLIDE` | 2 / 1, trần bằng `COST_VIDEO_EXPORT` | `PR-FLOW-07` |
| `DAILY_FREE_CURRICULUM_EXTRACTIONS` | 5 mỗi tài khoản/ngày | `PR-FLOW-12` |
| `DAILY_FREE_OUTLINE_RUNS` | 15 mỗi tài khoản/ngày | `PR-FLOW-03` |
| `DAILY_FREE_NARRATION_RUNS` | 10 mỗi tài khoản/ngày | `PR-FLOW-06` |
| `DAILY_FREE_NARRATION_PREVIEWS` | 30 mỗi tài khoản/ngày | `PR-FLOW-06` |

Hạn mức tính theo ngày UTC. Lỗi hệ thống không làm giáo viên mất lượt miễn phí. Cách đếm từng loại:

- **Đề xuất dàn ý, viết lời đọc**: đếm trong `lecture_jobs`, gồm lần thành công và lần đang chạy (để chạy nhiều bài cùng lúc không vượt được hạn mức). Lần lỗi hoặc bị **Dừng** được trả lại lượt, kể cả khi dừng lúc AI đã bắt đầu và credit không được hoàn. Xóa bài thì lượt đã dùng hôm nay được chuyển sang bộ đếm `deleted_*` ở bảng `users`, nên không lấy lại được lượt.
- **Tách chương trình**: đếm ở bảng `users` ngay khi gửi. Tách lỗi, hoặc xóa chương trình khi còn trong hàng đợi, thì được trả lại lượt. Xóa khi worker đã bắt đầu hoặc đã tách xong thì vẫn mất lượt.
- **Nghe thử**: đếm ở bảng `users`, chỉ sau khi đọc mới thành công. Nghe lại đoạn đã có không tính lượt; hai yêu cầu cùng lúc cho cùng một đoạn mới chỉ tính một lượt.
