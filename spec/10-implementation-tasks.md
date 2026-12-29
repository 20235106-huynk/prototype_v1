# 10. Danh Sách Công Việc Chi Tiết Theo Thẻ Trello & Pull Request (90 Cards)

Tài liệu này chia nhỏ toàn bộ lộ trình phát triển từ `prototype_v1` lên sản phẩm thực tế thành **90 thẻ Trello nguyên tử**. Track 0 (luồng sử dụng của giáo viên, theo [11-user-flow.md](11-user-flow.md)) được ưu tiên trước các phần mở rộng.
**Nguyên tắc vàng**: **1 Thẻ Trello = 1 Nhánh Git = 1 Pull Request nhỏ** (80–300 dòng code, làm trong 1–2.5 giờ) để người review đọc hiểu toàn bộ diff bằng mắt trong **5–15 phút**.

---

## Hướng dẫn dựng Bảng Trello (Trello Board Setup)

### 1. Các cột trên bảng (Trello Lists)
Tạo 6 cột theo thứ tự từ trái sang phải:
1. **`Backlog (Chờ lên lịch)`** — Toàn bộ thẻ chưa làm.
2. **`Ready (Đủ điều kiện làm)`** — Các thẻ đã hoàn tất thẻ phụ thuộc (`Blocked by`), lập trình viên có thể tự kéo về làm.
3. **`In Progress (Đang code)`** — Mỗi người chỉ nên kéo tối đa 1–2 thẻ vào cột này cùng lúc.
4. **`In Review (Đã mở PR)`** — Đã gắn link Pull Request vào thẻ, chờ thành viên khác review.
5. **`Staging / QA (Chờ test tích hợp)`** — PR đã merge vào nhánh chính, kiểm tra luồng thực tế.
6. **`Done (Hoàn tất)`** — Đã nghiệm thu xong.

### 2. Hệ thống Nhãn màu (Trello Labels)
- **Theo mảng chuyên môn**:
  - 🟢 `backend` — FastAPI, SQLAlchemy, Alembic, ARQ Worker (`apps/api`)
  - 🔵 `frontend` — Next.js 15, Giao diện người dùng & Studio (`apps/web`)
  - 🟣 `design-system` — `<SlideCanvas />`, `SlideElement`, Remotion (`packages/design-system`, `apps/renderer`)
  - 🟠 `ai-runpod` — Worker GPU `FLUX.2`, `TTS`, `vLLM` (`infra/runpod`)
  - ⚫ `devops` — Docker, Caddy, CI/CD, Backup, R2 (`infra/vps`, `.github`)
  - 🟡 `testing` — Kiểm thử tự động Pytest / Integration
- **Theo độ ưu tiên & Độ lớn PR**:
  - 🔴 `P0` (Nền tảng bắt buộc làm trước) · `P1` (Tính năng cốt lõi) · `P2` (Mở rộng & Tối ưu)
  - `Size-S` (~1h, <120 dòng) · `Size-M` (~1.5–2h, 120–200 dòng) · `Size-L` (~2.5h, 200–300 dòng)

### 3. Mẹo copy-paste nhanh vào Trello trong 5 giây
- **Tiêu đề thẻ Trello**: Copy nguyên dòng tiêu đề `### [PR-...] ...`.
- **Mô tả thẻ (Description)**: Copy khối *Thông tin*, *Giải thích bối cảnh* và *Phạm vi file* dán thẳng vào ô Description (Trello hỗ trợ sẵn Markdown).
- **Tạo Checklist tự động**: Trong thẻ Trello, tạo Checklist rồi copy toàn bộ các dòng dưới mục **Checklist triển khai & Review PR** dán thẳng vào ô *"Add an item"* → **Trello sẽ tự động tách mỗi dòng thành một ô tích riêng biệt!**

### 4. Quy ước chống đụng nhánh Migration Alembic (`Single-Head Rule`)
Dự án có **9 thẻ sinh file migration mới** nối tiếp `0002_custom_subject_packs.py`:
`PR-CORE-02` (`0003`) → `PR-FLOW-01` (`0004`) → `PR-FLOW-12` (`0005`) → `PR-PIPE-10` (`0006`) → `PR-CORE-01` (`0007`) → `PR-DS-02` (`0008`) → `PR-PIPE-09` (`0009`) → `PR-PIPE-02` (`0010`) → `PR-LIB-02` (`0011`).
- Số thật trong code đã lệch so với dãy trên: `main` đang dừng ở `0012_visual_elements.py`. `0013` dành cho `PR-PIPE-16`.
- Trước khi merge bất kỳ PR nào có thư mục `apps/api/alembic/versions/`, bắt buộc `git pull --rebase origin main` và kiểm tra `uv run alembic heads` chỉ trả về **đúng 1 head duy nhất** (nếu nhánh khác vừa chiếm mã revision trước đó, cập nhật lại `revision` và `down_revision` nối tiếp).

### 5. Sơ đồ luồng phụ thuộc giữa 8 Track (Phân công song song 2–4 người)

```mermaid
flowchart LR
    T0["Track 0: PR-FLOW-01..13\n(Luồng sử dụng của giáo viên)"]
    T1["Track 1: PR-TEST-01..06 & PR-CORE-01..07\n(Test & Gia cố lõi Backend)"]
    T2["Track 2: PR-PIPE-01..17\n(PDF 2 cột, hình gốc, hình khoa học, OCR nền, PPTX, Cache TTS)"]
    T3["Track 3: PR-FE-01..19\n(Web UX & Trình sửa SlideStudio)"]
    T4["Track 4: PR-DS-01..09\n(Design System 3 tầng theo môn)"]
    T5["Track 5: PR-LIB-01..07\n(Kho Visual Element AI tái sử dụng)"]
    T6["Track 6: PR-AI-01..06\n(Model thật trên Runpod GPU)"]
    T7["Track 7: PR-OPS-01..06\n(Tối ưu RAM, CI/CD & Production)"]

    T1 --> T0
    T0 --> T2
    T0 --> T3
    T1 --> T2
    T3 --> T4
    T4 --> T5
    T1 --> T5
    T6 --> T5
    T1 --> T7
```

---

## Bộ khung đã có sẵn trong code

Thẻ có dấu ✅ ở tiêu đề đã merge vào `main`; ô chưa tích trong thẻ đó là việc còn phải thử với người thật, model thật, hoặc chờ thẻ khác. Nhận thẻ nào thì tìm `TODO(PR-...)` của thẻ đó: `git grep -n "TODO(PR-FLOW-06)"`.

- **Đã xong phần cấu trúc**: bảng và migration `0003` → `0006`, kiểu dữ liệu vào ra của API, đường dẫn API, các trang web. Thẻ có nhắc tới những việc này thì chỉ cần làm phần còn lại.
- **Hình khoa học (`PR-PIPE-11` → `PR-PIPE-14`, `PR-FE-17`)**: đã có kiểu dữ liệu 10 loại hình, đường dẫn `PUT .../figure` (đã chạy), nút **Sửa hình**, khung vẽ Tectonic và mẫu của cả 10 loại trong `media/figures/`. AI đã điền `figure` khi soạn slide (`PR-PIPE-14`).
- **Một số file trong thẻ đã đổi chỗ**:

| Thẻ ghi | Nay nằm ở |
| :--- | :--- |
| `lectures/router.py` | `lectures/routes_lecture.py`, `routes_outline.py`, `routes_slides.py`, `routes_video.py`, `routes_share.py`, `routes_packs.py` |
| `workers/lecture_jobs.py` | `workers/runs/<loại lần chạy>.py` và `workers/common.py` |
| `apps/web/src/lib/api.ts` | `apps/web/src/lib/api/`, chia theo nhóm |
| `apps/web/src/app/page.tsx` | `apps/web/src/app/(teacher)/`; trang một bài giảng ở `features/lecture-workspace/` |

---

## Track 0: Luồng Sử Dụng Của Giáo Viên (13 Thẻ)

*(Thiết kế chi tiết xem tại [11-user-flow.md](11-user-flow.md) và [ADR 005](decisions/005-stepwise-lecture-flow.md))*

> **Cách gộp nhánh**: nhánh tích hợp `feat/user-flow` đã gộp vào `main`, nên mở PR thẳng vào `main`. **Trước khi làm các thẻ web `PR-FE-10` trở đi**: phỏng vấn 3–5 giáo viên theo mục 8 của [11-user-flow.md](11-user-flow.md).
>
> Phần web của luồng này là các thẻ `PR-FE-03`, `PR-FE-06`, `PR-FE-07` và `PR-FE-10` → `PR-FE-19` ở Track 3.

### `[PR-FLOW-01]` Tách bảng `lectures` khỏi `lecture_jobs` ✅
- **Labels**: `backend`, `P0`, `Size-L` (2.5h · ~260 dòng)
- **Blocked by**: `PR-TEST-01`, `PR-CORE-02`
- **Nhánh Git**: `feat/pr-flow-01-lectures-table`
- **Giải thích bối cảnh & Lý do**:
  `lecture_jobs` đang giữ cả nội dung bài giảng lẫn tiến độ, nên một lần xuất lại bị lỗi làm cả bài thành `failed`. Cần tách nội dung của giáo viên khỏi từng lần AI chạy.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/models.py` & `schemas.py`
  - `apps/api/alembic/versions/0004_split_lectures_from_jobs.py` *(mới)*
  - `apps/api/app/domains/__init__.py` & `apps/api/app/admin/views.py`
  - `apps/api/tests/test_lecture_models.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Tạo bảng `lectures` theo sơ đồ ở [02-database-and-billing.md](02-database-and-billing.md) (`material_id` cho phép `NULL` để lưu bài nháp sớm); thêm `lecture_id`, `kind`, `deck_snapshot`, `input_hash`, `video_chapters` vào `lecture_jobs`
  - [x] Thêm luôn trong migration này các cột nhỏ mà thẻ sau cần: `deck_previous_json`, `outline_source_hash`, `slides_source_hash`, `source_page_start/end`, `objectives`, `target_slide_ids`, `learning_materials.pages_read`, `material_sections.page_start/end`, `subject_packs.standards_json`, `users.daily_preview_count` và `users.preview_quota_date`
  - [x] `kind` gồm `outline`, `slides`, `slide_rewrite`, `image`, `narration`, `video`; thêm trạng thái `cancelled`
  - [x] Thêm chỉ mục duy nhất một phần trên `lecture_jobs.lecture_id` với điều kiện `status NOT IN ('completed', 'failed', 'cancelled')`
  - [x] Migration xóa và tạo lại `lecture_jobs`, không chuyển job cũ sang (chưa có dữ liệu thật); giữ nguyên các dòng `credit_transactions`, chỉ bỏ liên kết tới job đã xóa
  - [x] Viết test: hai lần chạy đang hoạt động trên cùng một bài bị PostgreSQL từ chối; lần chạy lỗi không đổi trạng thái bài giảng
  - [x] Review PR: `upgrade`, `downgrade -1`, `upgrade` chạy thông trên DB có dữ liệu mẫu

---

### `[PR-FLOW-02]` Tính phí và hoàn tiền theo từng lần chạy ✅
- **Labels**: `backend`, `P0`, `Size-M` (2h · ~180 dòng)
- **Blocked by**: `PR-FLOW-01`
- **Nhánh Git**: `feat/pr-flow-02-per-run-billing`
- **Giải thích bối cảnh & Lý do**:
  Hiện tiền được thu một lần cho cả bài, xuất lại lỗi không được hoàn, và job lỗi đã hoàn tiền vẫn có thể gửi slide lên để xuất video miễn phí.
- **File chạm tới**:
  - `apps/api/app/domains/credits/service.py`
  - `apps/api/app/core/config.py` & `.env.example`
  - `apps/api/app/domains/lectures/runs.py` *(mới)*
  - `apps/api/app/workers/lecture_jobs.py`
  - `apps/api/tests/test_run_billing.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Viết một hàm `start_run(lecture, kind)` dùng chung: kiểm tra trạng thái, tính phí, tạo lần chạy, trừ credit và commit trong cùng giao dịch, rồi mới đưa vào hàng đợi
  - [x] Nếu đưa vào hàng đợi thất bại: đánh dấu lần chạy `failed` và hoàn tiền ngay
  - [x] Hoàn đúng `credit_cost` của lần chạy bị lỗi cho mọi `kind`, kể cả khi quá thời gian (`CancelledError`); worker tắt chủ động để ARQ chạy lại thì không hoàn
  - [x] Thay `COST_VIDEO_GENERATION` bằng `COST_VIDEO_EXPORT=15`; bỏ `estimate_upgrade_delta`; thêm `COST_OVER_QUOTA_RUN=1` và các biến hạn mức miễn phí theo ngày (`DAILY_FREE_*`) theo bảng cuối [02](02-database-and-billing.md)
  - [x] Viết hàm kiểm tra hạn mức miễn phí ngày theo `user_id` (đếm lần thành công và lần đang chạy trong ngày UTC, xem [02](02-database-and-billing.md)): còn lượt thì `cost = 0`, hết lượt thì `cost = COST_OVER_QUOTA_RUN`; thêm `GET /lectures/{id}/estimate` trả rõ phí thực tế và số lượt miễn phí còn lại hôm nay
  - [x] Viết test: bấm đúp chỉ trừ một lần và lần sau nhận `409`; thiếu credit nhận `402` và không tạo lần chạy; vượt hạn mức ngày chuyển sang thu `1 credit` và lỗi vẫn được hoàn; Redis lỗi thì số dư không đổi
  - [x] Review PR: Mọi khoản trừ credit đều khóa dòng qua `CreditService` kèm `idempotency_key` hoàn tiền khi lỗi

---

### `[PR-FLOW-03]` API bài nháp và lần chạy đề xuất dàn ý ✅
- **Labels**: `backend`, `P0`, `Size-L` (2.5h · ~250 dòng)
- **Blocked by**: `PR-FLOW-02`, `PR-FLOW-10`, `PR-FLOW-13`
- **Nhánh Git**: `feat/pr-flow-03-draft-and-outline`
- **Giải thích bối cảnh & Lý do**:
  Giáo viên cần thấy và sửa dàn ý trước khi trả tiền soạn slide. Đầu vào phải theo cách giáo viên nghĩ: lớp, bài, thời lượng.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/router.py` & `schemas.py` & `composer.py`
  - `apps/api/app/workers/lecture_jobs.py` & `settings.py`
  - `apps/api/tests/test_outline_flow.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `POST /lectures` tạo bài nháp (cho phép `material_id = None` lúc lưu nháp sớm) với `grade_level`, `duration_minutes`, `teaching_goals`; `PATCH /lectures/{id}` cho sửa cả thông tin tiết dạy, `material_id`, khoảng trang và `curriculum_item_id`, không trừ credit
  - [x] Thêm `minutes`, `activity` và `objectives` vào `ChapterBlueprint`; số slide để trống trừ khi giáo viên đặt trước (đổi ở `PR-PIPE-03`)
  - [x] Tách `_plan_curriculum` thành lần chạy `outline`, lưu `outline_json` và `outline_source_hash`; chỉ chuyển `draft` sang `outline_ready`, bài đang `slides_ready` giữ nguyên trạng thái; tính `outline_outdated` khi thông tin Bước 1 đã đổi
  - [x] `PUT /lectures/{id}/outline` cho phép lưu cả dàn ý giáo viên tự viết từ `draft` (chuyển sang `outline_ready`), kiểm tra `content_version` và mã `sec_XX` có thật; nếu bài đã có slide thì tính `slides_outdated`; áp dụng hạn mức ngày `DAILY_FREE_OUTLINE_RUNS` (vượt ngưỡng thu `1 credit` qua `start_run`)
  - [x] SSE theo bài giảng: gửi `snapshot` lấy từ DB **sau khi** đã đăng ký kênh Redis, và không giữ phiên DB trong lúc phát
  - [x] Dàn ý chỉ dùng mục `sec_XX` trong khoảng trang của bài
  - [x] Viết test: đề xuất lại dàn ý khi đã có slide thì slide và trạng thái không đổi
  - [x] Viết test: đề xuất lại bị lỗi thì dàn ý cũ còn nguyên; hai tab lưu cùng lúc thì tab sau nhận `409`
  - [x] Review PR: Giới hạn độ dài tên bài khớp giữa `Lecture.title` và `SlideDeckSpec.deck_title`

---

### `[PR-FLOW-04]` Lần chạy soạn slide từ dàn ý đã duyệt và nút Tạo nhanh ✅
- **Labels**: `backend`, `P0`, `Size-L` (2.5h · ~240 dòng)
- **Blocked by**: `PR-FLOW-03`
- **Nhánh Git**: `feat/pr-flow-04-slides-run`
- **Giải thích bối cảnh & Lý do**:
  Đây là bước đưa bài tới trạng thái dùng được để đứng lớp. AI phải soạn đúng theo dàn ý giáo viên đã sửa, không tự lập dàn ý mới.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/composer.py` & `router.py`
  - `apps/api/app/media/slide_spec.py`
  - `apps/api/app/workers/lecture_jobs.py`
  - `packages/design-system/src/types/slide.ts`
  - `apps/api/tests/test_slides_run.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `POST /lectures/{id}/slides` soạn slide từ `outline_json` (tối đa `MAX_DECK_SLIDES` slide), chỉ gắn hình có sẵn; chỗ thiếu hình giữ `image_prompt` và `image_hint`, không gọi model vẽ hình; chỉ thay `deck_json` và cập nhật `slides_source_hash` khi cả lần chạy thành công
  - [x] `POST /lectures/{id}/quick-create` thu luôn `COST_SLIDE_GENERATION` ngay từ đầu qua một lần chạy `slides` có cờ `propose_outline=True` (worker tự lên dàn ý lưu vào `outline_json` rồi soạn slide luôn; lỗi ở chặng nào cũng hoàn đủ 10 credit)
  - [x] Cho phép `narration_script` rỗng và ngừng sinh lời đọc ở bước này
  - [x] Thêm `slide_id` cố định cho từng slide ở cả Python và TypeScript; bài cũ được cấp khi đọc lên lần đầu và lưu lại
  - [x] Khi `slides` thành công, chuyển bộ slide cũ sang `deck_previous_json` trong cùng giao dịch
  - [x] Thêm `grounding_status` (`grounded` | `needs_review` | `manual`), `grounding_issues`, `teacher_edited`, `teacher_reviewed`; bước kiểm tra lỗi hoặc không đạt sau số vòng tối đa thì đặt `needs_review`, không tự cho đạt
  - [x] Viết test: dàn ý sửa thành 4 phần thì slide đúng 4 phần; soạn lỗi thì slide cũ còn và tiền được hoàn; `ImageGenService` không bị gọi lần nào
  - [x] Review PR: Mock Mode sinh đúng số slide trong dàn ý thay vì luôn 4 slide

---

### `[PR-FLOW-05]` Lưu slide không kéo theo xuất file và AI soạn lại một slide ✅
- **Labels**: `backend`, `P0`, `Size-M` (2h · ~190 dòng)
- **Blocked by**: `PR-FLOW-04`
- **Nhánh Git**: `feat/pr-flow-05-save-deck`
- **Giải thích bối cảnh & Lý do**:
  `PATCH /deck` hiện vừa lưu vừa xuất lại toàn bộ, không kiểm tra trạng thái, và nhận `image_url` tùy ý từ client để worker tải về.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/router.py` & `schemas.py` & `composer.py`
  - `apps/api/app/media/slide_renderer.py`
  - `apps/api/tests/test_deck_editing.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `PATCH /lectures/{id}/deck` chỉ lưu (tối đa `MAX_DECK_SLIDES` slide), trả `200`, tăng `content_version`; khóa theo phạm vi: trả `409` nếu đang chạy `outline`/`slides`, hoặc nếu sửa nội dung của slide nằm trong `target_slide_ids` của lần chạy `slide_rewrite`/`image` đang hoạt động (các slide khác vẫn lưu bình thường), hoặc khi `content_version` đã cũ
  - [x] Bỏ `image_url` và `audio_url` khỏi dữ liệu client gửi; máy chủ giữ hoặc gắn media theo ID thuộc bài giảng
  - [x] Slide thêm mới (`slide_id = None`) được gắn `grounding_status = "manual"`. Slide có nội dung thay đổi đặt `teacher_edited = true`, giữ nguyên `grounding_status`; khi `teacher_reviewed = true` đã bật thì giữ qua các lần sửa tay và chỉ reset về `false` khi chạy `slide_rewrite`
  - [x] `POST /lectures/{id}/slides/{slide_id}/rewrite` là lần chạy `slide_rewrite` qua `start_run`: soạn lại một slide từ các mục nguồn của nó, cất bản cũ vào `previous_slide` ngay trên slide đó (không đụng tới `deck_previous_json`), các slide khác không đổi
  - [x] `POST /lectures/{id}/deck/restore` đổi chỗ `deck_json` và `deck_previous_json`; thêm `POST /lectures/{id}/slides/{slide_id}/restore` đổi chỗ riêng một slide với `previous_slide` của nó
  - [x] Viết test: sửa chính tả ở slide `needs_review` thì cảnh báo còn; khôi phục hai lần thì về đúng bản ban đầu
  - [x] Bật autoescape khi dựng HTML5, dựng theo yêu cầu thay vì mỗi lần lưu
  - [x] Viết test: gửi URL nội bộ không làm worker tải; nội dung `vector<int>` hiển thị đúng trong HTML
  - [x] Review PR: Lưu 20 lần liên tiếp không tạo job hay giao dịch credit nào

---

### `[PR-FLOW-06]` Lần chạy viết lời đọc và nghe thử một slide ✅
- **Labels**: `backend`, `P1`, `Size-M` (2h · ~180 dòng)
- **Blocked by**: `PR-FLOW-05`, `PR-PIPE-05`
- **Nhánh Git**: `feat/pr-flow-06-narration-run`
- **Giải thích bối cảnh & Lý do**:
  Lời đọc cho học sinh tự xem phải đầy đủ hơn ghi chú đứng lớp, và phải viết từ slide giáo viên đã duyệt. Nghe thử giúp chọn giọng trước khi trả tiền dựng video.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/composer.py` & `router.py`
  - `apps/api/app/workers/lecture_jobs.py`
  - `apps/api/app/media/slide_spec.py`
  - `apps/api/tests/test_narration_run.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Lần chạy `narration` viết `narration_script` từ phần chữ nhìn thấy và thông số `figure` của từng slide; không sửa trường nào khác
  - [x] Prompt yêu cầu viết công thức, đơn vị, mũi tên và ký hiệu thành lời theo ngữ cảnh của môn (`→` là "suy ra", "tạo thành" hay "tiến tới"), không để lại LaTeX
  - [x] Lời đọc giáo viên tự sửa còn LaTeX hoặc mũi tên thì báo "lời đọc còn ký hiệu"; giáo viên có thể nhờ AI viết lại thành lời rồi xem lại, không tự thay
  - [x] Lưu `narration_source_hash` trên từng slide, tính từ phần chữ nhìn thấy + thông số `figure` (cùng dấu hiệu đổi/gỡ hình ở bố cục `visual_focus`, `image_split`), không gồm ghi chú, màu, số thứ tự
  - [x] Mặc định chỉ viết cho slide chưa có hoặc đã cũ; lời đọc giáo viên tự sửa chỉ bị thay khi được yêu cầu rõ trong `overwrite_slide_ids`; có thao tác xác nhận "Vẫn khớp" để cập nhật dấu vết
  - [x] `POST /lectures/{id}/narration/preview` đọc thử một slide, lưu theo `audio_hash` để dùng lại khi dựng; nghe lại đoạn đã có không tính lượt; áp dụng hạn mức miễn phí ngày theo tài khoản (`DAILY_FREE_NARRATION_RUNS`, `DAILY_FREE_NARRATION_PREVIEWS`), vượt ngưỡng thu `1 credit` (chỉ thu khi đọc xong và lưu được âm thanh, nên lỗi thì chưa thu gì và không có bước hoàn)
  - [x] Viết test: sửa chữ hoặc sửa thông số `figure` ở slide 3 thì slide 3 báo cần xem lại; đổi thứ tự hoặc sửa ghi chú thì không slide nào báo; lời đọc sửa tay không bị mất
  - [ ] Review PR: Lời đọc không chứa ký hiệu LaTeX hoặc Markdown

---

### `[PR-FLOW-07]` Lần chạy dựng video từ bản chụp slide và phí xuất lại ✅
- **Labels**: `backend`, `P1`, `Size-L` (2.5h · ~250 dòng)
- **Blocked by**: `PR-FLOW-06`
- **Nhánh Git**: `feat/pr-flow-07-video-run`
- **Giải thích bối cảnh & Lý do**:
  Video phải khớp với slide tại lúc bấm nút, không làm hỏng slide khi lỗi, và chỉ thu tiền cho phần phải làm lại.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/router.py`
  - `apps/api/app/workers/lecture_jobs.py`
  - `apps/api/app/domains/credits/service.py`
  - `apps/api/tests/test_video_run.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `POST /lectures/{id}/videos` chụp slide vào `deck_snapshot`, từ chối `409` kèm danh sách `slide_id` nếu lời đọc thiếu hoặc đã cũ
  - [x] Lưu file theo ID lần chạy để video cũ còn nguyên cho tới khi video mới xong; tính và lưu `video_chapters` (tiêu đề phần/slide và mốc giây bắt đầu) vào `lecture_jobs`
  - [x] Tính `input_hash` và trả `video_outdated`; sửa `speaker_notes` không làm video bị coi là cũ
  - [x] Viết hàm `plan_video_update` theo bảng ở mục "Cập nhật video khi slide đã đổi": trả slide phải viết lại/xem lại lời đọc, slide phải đọc lại giọng và phí; `/estimate` dùng chung hàm này
  - [x] Tính phí theo số slide có `audio_hash` khác video thành công gần nhất (không phụ thuộc cache nghe thử), 2 credit cố định + 1 credit mỗi slide, tối đa 15, các mức đặt trong cấu hình (mục 5 của [11-user-flow.md](11-user-flow.md))
  - [x] Bỏ `rerender_lecture_job`
  - [x] Viết test: sửa slide trong lúc dựng không ảnh hưởng video; dựng lỗi thì video cũ vẫn phát được và tiền được hoàn
  - [x] Review PR: Số tiền ở `/estimate` luôn bằng số tiền thực trừ

---

### `[PR-FLOW-08]` Link chia sẻ video cho học sinh và kho lưu trữ riêng tư ✅
- **Labels**: `backend`, `devops`, `P1`, `Size-M` (2h · ~180 dòng)
- **Blocked by**: `PR-FLOW-07`
- **Nhánh Git**: `feat/pr-flow-08-share-link`
- **Giải thích bối cảnh & Lý do**:
  Video hiện nằm ở URL công khai cố định nên không thu hồi được. Học sinh cần xem mà không phải tạo tài khoản.
- **File chạm tới**:
  - `apps/api/app/core/storage.py` & `config.py`
  - `apps/api/app/domains/lectures/router.py`
  - `apps/api/app/domains/materials/router.py`
  - `docker-compose.yml` & `.env.example`
  - `apps/api/tests/test_share_link.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Thêm bucket riêng tư cho video và tài liệu gốc; `StorageProvider` cấp URL có hạn
  - [x] `PUT` và `DELETE /lectures/{id}/share` tạo hoặc xóa `share_token` ngẫu nhiên khó đoán; bật lại thì tạo token mới
  - [x] `GET /share/{token}` trả tên bài, danh sách mốc thời gian `chapters` và URL video có hạn (đủ cho một buổi xem và cho phép trang học sinh xin lại khi hết hạn); giới hạn tần suất theo IP
  - [x] Link luôn trả video thành công mới nhất; thêm `GET /lectures/{id}/video.mp4` cho giáo viên tải
  - [x] Viết test: tắt link thì trả `404`; response không chứa ghi chú, email hay slide; URL trực tiếp vào bucket riêng bị từ chối
  - [x] Review PR: Ghi rõ URL đã cấp còn dùng được tới khi hết hạn, nên đặt hạn ngắn nhưng đủ để xem hết video

---

### `[PR-FLOW-09]` Nhân bản bài giảng cho lớp khác hoặc năm sau ✅
- **Labels**: `backend`, `P2`, `Size-S` (1h · ~90 dòng)
- **Blocked by**: `PR-FLOW-05`
- **Nhánh Git**: `feat/pr-flow-09-duplicate-lecture`
- **Giải thích bối cảnh & Lý do**:
  Giáo viên thường dạy một bài cho nhiều lớp và dạy lại vào năm sau.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/router.py`
  - `apps/api/app/core/storage.py`
  - `apps/api/tests/test_duplicate_lecture.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `POST /lectures/{id}/duplicate` chép thông tin, dàn ý và slide; đặt `source_lecture_id`; không chép video, lần chạy và link chia sẻ
  - [x] Chép file hình sang thư mục của bài mới để xóa bài gốc không làm mất hình
  - [x] Viết test: sửa hoặc xóa bài gốc không ảnh hưởng bản sao; không phát sinh giao dịch credit
  - [x] Review PR: Người khác không nhân bản được bài không thuộc về mình

---

### `[PR-FLOW-10]` Chọn khoảng trang cần dạy trong tài liệu ✅
- **Labels**: `backend`, `P0`, `Size-M` (2h · ~200 dòng)
- **Blocked by**: `PR-TEST-04`, `PR-FLOW-01`
- **Nhánh Git**: `feat/pr-flow-10-page-range`
- **Giải thích bối cảnh & Lý do**:
  Code luôn đọc 30 trang đầu file. Bài cần dạy thường nằm giữa sách, nên bài giảng được soạn từ sai nội dung.
- **File chạm tới**:
  - `apps/api/app/domains/materials/parser.py` & `indexer.py` & `router.py` & `schemas.py`
  - `apps/api/tests/test_page_range.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `POST /materials/upload` hỗ trợ nhận bộ 1..30 file ảnh chụp trang sách (`.png`, `.jpg`, `.jpeg`, `.webp`, tổng ≤ 25 MB) gộp theo thứ tự thành một học liệu nhiều trang (`page_count = số ảnh`)
  - [x] PDF dài hơn `OCR_MAX_PAGES` khi tải lên chỉ trả `page_count`, chưa đọc chữ
  - [x] `POST /materials/{id}/pages` đọc khoảng đã chọn; giới hạn áp cho khoảng; bỏ qua trang đã có trong `pages_read` nhưng lấy tiêu đề mục cuối cùng của trang liền trước làm ngữ cảnh để đầu khoảng mới không mất tiêu đề cha
  - [x] Mục mới nối tiếp mã `sec_XX`, không đổi mã cũ; lưu `page_start`, `page_end` để lọc và sắp theo trang
  - [x] `GET /materials/{id}/pages/{page}/preview` trả ảnh nhỏ, kiểm tra quyền sở hữu
  - [x] Viết test: PDF 150 trang, chọn 84–88 thì chỉ có nội dung các trang đó; đọc thêm 90–92 không làm đổi bài giảng cũ
  - [x] Review PR: Khoảng ngược, ngoài file hoặc quá 30 trang trả `422` với lý do rõ ràng

---

### `[PR-FLOW-11]` Dừng một lần chạy đang hoạt động ✅
- **Labels**: `backend`, `P1`, `Size-S` (1.5h · ~110 dòng)
- **Blocked by**: `PR-FLOW-04`
- **Nhánh Git**: `feat/pr-flow-11-cancel-run`
- **Giải thích bối cảnh & Lý do**:
  Bấm nhầm thì giáo viên phải chờ hết lần chạy và bài bị khóa sửa trong lúc đó.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/runs.py` & `router.py`
  - `apps/api/app/workers/lecture_jobs.py`
  - `apps/api/tests/test_cancel_run.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `POST /lectures/{id}/runs/{job_id}/cancel` khóa dòng lần chạy rồi đặt `cancelled`; gọi lại lần hai không đổi gì
  - [x] Worker kiểm tra trạng thái trước mỗi chặng và trong giao dịch ghi kết quả cuối, nên lần chạy đã dừng không bao giờ ghi đè nội dung
  - [x] Còn trong hàng đợi (`queued`), hoặc là lần chạy `video` chưa phát sinh đọc giọng mới và vẫn đang xếp hàng chờ ở `renderer`, thì hoàn đủ; đã bắt đầu xử lý thì không hoàn (mục 5 của [11-user-flow.md](11-user-flow.md)); gửi tín hiệu hủy sang `renderer` nếu đang dựng video để giải phóng CPU ngay
  - [x] Viết test: dừng đúng lúc worker sắp ghi kết quả thì chỉ một bên thắng, tiền và nội dung khớp nhau
  - [x] Review PR: Dừng xong thì chạy lại được ngay, không vướng `409`

---

### `[PR-FLOW-12]` Nạp chương trình dạy của người dùng ✅
- **Labels**: `backend`, `P1`, `Size-L` (2.5h · ~280 dòng)
- **Blocked by**: `PR-FLOW-03`
- **Nhánh Git**: `feat/pr-flow-12-curriculum-import`
- **Giải thích bối cảnh & Lý do**:
  Chương trình khác nhau theo trường, môn và năm, nên không viết cứng. Giáo viên nạp chương trình của mình một lần rồi chọn bài từ đó.
- **File chạm tới**:
  - `apps/api/app/domains/curricula/` *(mới: models, schemas, service, router)*
  - `apps/api/alembic/versions/0005_curricula.py` *(mới)*
  - `apps/api/app/domains/__init__.py` & `apps/api/app/main.py` & `apps/api/app/admin/views.py`
  - `apps/api/app/workers/settings.py`
  - `apps/api/tests/test_curricula.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Tạo bảng `curricula`, `curriculum_items` và API theo [06, mục 1.4](06-api-and-realtime-events.md); dùng lại bộ đọc file của học liệu và bổ sung đọc bảng tính `.xlsx` (`openpyxl`)
  - [x] AI tách bảng chạy nền (tách theo từng chặng nếu tài liệu dài nhiều trang/cả năm để không bị cắt cụt cuối bảng), kết quả theo schema cố định; ô không có trong file để rỗng; áp dụng hạn mức ngày `DAILY_FREE_CURRICULUM_EXTRACTIONS` (vượt ngưỡng thu `1 credit`, lỗi tự hoàn)
  - [x] Bản tách xong ở `draft`; chỉ bản `ready` do giáo viên duyệt mới chọn được khi tạo bài
  - [x] Lỗi hoặc quá thời gian thì đặt `failed`, vẫn cho nhập tay
  - [x] Tạo bài với `curriculum_item_id` thì chép tên bài, lớp, `objectives`, quy đổi `periods` sang `duration_minutes` (mặc định 45 phút/tiết nếu chưa truyền) và gợi ý khoảng trang từ `page_label` sang `lectures`
  - [x] Viết test: người khác không đọc được bản riêng tư; sửa hoặc xóa chương trình không đổi bài đã tạo; bảng nhập tay chạy được khi LLM tắt
  - [x] Review PR: Không có tên môn, lớp hay yêu cầu cần đạt nào viết cứng trong code hoặc prompt

---

### `[PR-FLOW-13]` Tiêu chuẩn đầu vào, đầu ra theo gói môn học ✅
- **Labels**: `backend`, `P0`, `Size-M` (2h · ~190 dòng)
- **Blocked by**: `PR-FLOW-01`
- **Nhánh Git**: `feat/pr-flow-13-subject-standards`
- **Giải thích bối cảnh & Lý do**:
  Dàn ý đang đi theo mục lục tài liệu thay vì khung tiết dạy, và hệ thống không biết bài còn thiếu gì so với yêu cầu của môn.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/standards/defaults.json` *(mới)*
  - `apps/api/app/domains/lectures/packs.py` & `schemas.py` & `pack_assistant.py`
  - `apps/api/app/domains/lectures/standards_check.py` *(mới)*
  - `apps/api/tests/test_subject_standards.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Mở rộng `BUILTIN_SUBJECT_PACKS` lên **7 gói môn học mặc định** (thêm `natural_sciences` — Sinh–Địa–KHTN, và `literature_history` — Ngữ văn–Lịch sử)
  - [x] Định nghĩa schema (`natural_sciences` để trống `figure_kinds`) `lesson_structure`, `required_inputs`, `required_outputs`, `figure_kinds` trong `defaults.json`
  - [x] "Tạo bản của tôi" từ gói có sẵn thành gói riêng sửa được
  - [x] Hàm chọn khung tiết nhận khung của chương trình nếu có (`PR-FLOW-12` nối vào), rồi tới gói môn, rồi `general`
  - [x] Hàm kiểm tra đầu vào (sau khi đọc tài liệu) và đầu ra (sau khi soạn) trả danh sách thiếu, không chặn; `PR-FLOW-03` và `PR-FLOW-04` gọi các hàm này
  - [x] Slide có câu hỏi do AI đặt thêm mang `needs_review` kèm lý do
  - [x] Viết test: sửa tiêu chuẩn trong gói riêng thì kết quả kiểm tra đổi theo mà không sửa code
  - [x] Review PR: Nội dung `defaults.json` khớp bảng ở [05, mục 3.3](05-document-and-lecture-pipeline.md)

---

## Track 1: Kiểm Thử Tự Động, Bảo Mật API & Độ Bền Dữ Liệu Lõi (13 Thẻ)

### `[PR-TEST-01]` Dựng khung chạy `pytest-asyncio` và DB Rollback Fixture ✅
- **Labels**: `backend`, `testing`, `P0`, `Size-S` (1.5h · ~120 dòng)
- **Blocked by**: Không (Làm đầu tiên ở mảng Backend)
- **Nhánh Git**: `test/pr-test-01-pytest-harness`
- **Giải thích bối cảnh & Lý do**:
  `apps/api/pyproject.toml` đã cài sẵn `pytest` và `pytest-asyncio`, nhưng dự án chưa có thư mục `apps/api/tests/` và chưa có cơ chế cô lập dữ liệu khi chạy test. Nếu test ghi thẳng vào PostgreSQL mà không rollback bằng `SAVEPOINT`, dữ liệu rác sẽ làm hỏng môi trường dev và các test chạy sau sẽ phụ thuộc vào thứ tự chạy của test trước.
- **File chạm tới**:
  - `apps/api/pyproject.toml`
  - `apps/api/tests/__init__.py` *(mới)*
  - `apps/api/tests/conftest.py` *(mới)*
  - `apps/api/tests/test_health.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Khai báo `[tool.pytest.ini_options]` với `asyncio_mode = "auto"` và `testpaths = ["tests"]` trong `apps/api/pyproject.toml`
  - [x] Trong `conftest.py`, gán `os.environ` **ngay ở đầu file (trước khi `import app.main`)** cho `LLM_MOCK_MODE=true`, `IMAGE_GEN_MOCK_MODE=true`, `TTS_MOCK_MODE=true`, `OCR_MOCK_MODE=true`, `STORAGE_BACKEND="local"` và `LOCAL_STORAGE_DIR` trỏ vào thư mục tạm (kèm `get_settings.cache_clear()` nếu cần do singleton `@lru_cache` trong `app/core/config.py`) để `app.mount("/storage", ...)` kích hoạt đúng và test chạy offline 100%
  - [x] Viết fixture `db_session` dùng `SAVEPOINT` (`begin_nested`) và override dependency `get_db` của FastAPI để mọi lệnh `commit()` bên trong route tự động được `rollback()` sạch khi kết thúc hàm test
  - [x] Viết fixture `client` bọc `httpx.AsyncClient(transport=ASGITransport(app=app))` và bài test `GET /health` trả về `200`
  - [x] Review PR: Chạy `cd apps/api && uv run pytest -v` xanh trong <3 giây và xác nhận bảng `users` trong DB local không bị sinh thêm dữ liệu thừa

---

### `[PR-TEST-02]` Bộ test Đăng nhập, Làm mới JWT, Khóa đăng ký & Phân quyền `/admin` ✅
- **Labels**: `backend`, `testing`, `P0`, `Size-M` (1.5h · ~160 dòng)
- **Blocked by**: `PR-TEST-01`
- **Nhánh Git**: `test/pr-test-02-auth-and-admin`
- **Giải thích bối cảnh & Lý do**:
  Mảng `app/domains/auth/` bảo vệ hạn mức GPU của hệ thống thông qua nhiều chốt: tắt đăng ký tự do (`ALLOW_PUBLIC_REGISTRATION=false`), phân tách `access_token` với `refresh_token`, hỗ trợ truyền `?token=<jwt>` riêng cho luồng SSE (`deps.py`), khóa tài khoản `is_active=False` và giới hạn `/api/v1/admin/*` cho `role=admin`. Cần khóa bằng test tự động để tránh vô tình làm hở quyền ở các PR sau.
- **File chạm tới**:
  - `apps/api/tests/conftest.py`
  - `apps/api/tests/test_auth_and_admin.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Bổ sung fixture tạo sẵn `normal_user` (+ header JWT) và `admin_user` (+ header JWT) trong `conftest.py`
  - [x] Viết test `POST /api/v1/auth/login` (đúng/sai mật khẩu) và xác nhận `POST /api/v1/auth/register` trả `403` khi tắt đăng ký công khai
  - [x] Viết test `POST /api/v1/auth/refresh`: dùng `refresh_token` cấp lại token mới thành công; cố tình truyền `access_token` vào trường `refresh_token` phải bị chặn `401`
  - [x] Viết test phân quyền: user thường gọi `/api/v1/admin/users` bị chặn `403`; user bị Admin khóa (`is_active=False`) gọi `/auth/me` hoặc truyền `?token=` vào SSE lập tức bị chặn `403`
  - [x] Review PR: Kiểm tra không có mật khẩu hay secret thật nào bị hardcode ngoài giá trị giả lập trong test

---

### `[PR-TEST-03]` Bộ test Sổ cái Credit: Chống trừ trùng đồng thời (`FOR UPDATE`) & Hoàn tiền ✅
- **Labels**: `backend`, `testing`, `P0`, `Size-M` (2h · ~180 dòng)
- **Blocked by**: `PR-TEST-01`
- **Nhánh Git**: `test/pr-test-03-credit-ledger`
- **Giải thích bối cảnh & Lý do**:
  `CreditService` (`app/domains/credits/service.py`) là nơi giữ tiền của hệ thống, sử dụng khóa dòng `SELECT ... FOR UPDATE` để ngăn người dùng bấm tạo 2 bài giảng cùng lúc trên 2 tab khi số dư chỉ còn đủ cho 1 bài. Cần bài test mở 2 kết nối DB thật sự chạy song song để chứng minh khóa dòng hoạt động đúng.
- **File chạm tới**:
  - `apps/api/tests/test_credits.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Viết test cạnh tranh (Concurrency): tạo user có `30 credits`, mở 2 `AsyncSession` độc lập cùng gọi `asyncio.gather` trừ `25 credits` → đúng 1 bên thành công (`balance_after = 5`), 1 bên trả `402 Payment Required`
  - [x] Không viết test cho `estimate_upgrade_delta`: hàm này bị bỏ ở `PR-FLOW-02`
  - [x] Viết test `refund_for_job`: cộng trả đúng số tiền và sinh bản ghi `CreditTransactionType.JOB_REFUND` khớp với `users.credit_balance`
  - [x] Viết test ca biên: gọi `adjust_credits` với `amount = 0` phải trả lỗi `400 Bad Request`
  - [x] Review PR: Kiểm tra bài test concurrency thực sự dùng 2 session PostgreSQL riêng biệt chứ không chạy tuần tự trên cùng 1 session

---

### `[PR-TEST-04]` Bộ test Upload 5 định dạng Học liệu & Chia mục lục `sec_XX` ✅
- **Labels**: `backend`, `testing`, `P0`, `Size-M` (2h · ~190 dòng)
- **Blocked by**: `PR-TEST-02`
- **Nhánh Git**: `test/pr-test-04-materials-parser`
- **Giải thích bối cảnh & Lý do**:
  `DocumentProcessor` (`app/domains/materials/parser.py`) và `MaterialIndexer` (`indexer.py`) xử lý `.md`/`.txt`, `.docx`, `.pptx`, `.pdf` và ảnh `.png`/`.jpg`. Việc sinh các file mẫu nhỏ ngay trong bộ nhớ RAM để test tự động giúp team tự tin sửa bộ đọc PDF/OCR ở Track 2 mà không sợ làm hỏng các định dạng còn lại.
- **File chạm tới**:
  - `apps/api/tests/test_materials.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Viết hàm tạo byte mẫu trong RAM cho `.md`, `.docx` (có đoạn văn + bảng), `.pptx` (2 slide + ghi chú), `.pdf` (có lớp chữ > 60 ký tự bằng `fitz`) và `.png` (bằng `Pillow`)
  - [x] Gửi từng loại file vào `POST /api/v1/materials/upload`: xác nhận PDF có chữ đặt `ocr_used = False`, ảnh `.png` đặt `ocr_used = True`, và bảng `material_sections` sinh ra các dòng `sec_01`, `sec_02` đúng thứ tự
  - [x] Viết test chặn file sai định dạng (`.exe` → `400`), file không có chữ (`422`) và file vượt quá 25 MB (`413`)
  - [x] Review PR: Xác nhận không có file nhị phân mẫu nào bị commit cứng vào Git (tất cả sinh trong RAM khi chạy test)

---

### `[PR-TEST-05]` Bộ test Quyền riêng tư & Luồng AI tạo Gói môn học tùy chỉnh (`CustomSubjectPack`) ✅
- **Labels**: `backend`, `testing`, `P1`, `Size-S` (1.5h · ~150 dòng)
- **Blocked by**: `PR-TEST-02`
- **Nhánh Git**: `test/pr-test-05-subject-packs`
- **Giải thích bối cảnh & Lý do**:
  Giáo viên có thể tự tạo gói môn học riêng (`is_public=False`) qua `PackAssistantService` (`pack_assistant.py`), còn Admin có thể công khai một bản sao của gói đó (gói gốc giữ nguyên). Phải đảm bảo người dùng khác không thể đọc, ghi đè, xóa hoặc mượn `slug` gói riêng tư của người khác, và không ai xóa được 7 gói mặc định của hệ thống.
- **File chạm tới**:
  - `apps/api/tests/test_subject_packs.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Test `POST /api/v1/packs/generate-draft` (chế độ Mock) sinh đủ bản nháp `SubjectPackDraft` hợp lệ mà không trừ credit (`COST_PACK_ASSISTANT=0`)
  - [x] Test cô lập quyền riêng tư: User A lưu gói `is_public=False` → User B gọi `GET /packs` không thấy, gọi `PUT` hoặc `DELETE` vào `slug` của A bị từ chối, truyền `slug` của A vào `resolve_subject_pack` tự fallback về `general`
  - [x] Test chia sẻ công khai: Admin bật `is_public=True` cho gói của giáo viên → mọi user đều thấy bản sao trong `GET /packs`, gói gốc vẫn riêng tư
  - [x] Test bảo vệ gói hệ thống: gọi `DELETE /api/v1/packs/general` hoặc một trong 7 gói mặc định bị từ chối `400`/`404`
  - [x] Review PR: Đảm bảo kiểm tra đủ cả 3 quyền: chủ sở hữu, người dùng khác và Admin

---

### `[PR-TEST-06]` Thử cả hệ thống bằng trình duyệt thật trên GitHub Actions
- **Labels**: `testing`, `dev-ops`, `P1`, `Size-M` (4h · ~350 dòng)
- **Blocked by**: `PR-FE-17`, `PR-OPS-02`
- **Nhánh Git**: `test/pr-test-06-browser-flow`
- **Giải thích bối cảnh & Lý do**:
  Test hiện có chỉ kiểm tra từng phần của API và các hàm của web. Chưa có gì thử lúc web, API, worker, renderer và kho file chạy cùng nhau, nên lỗi ở chỗ ghép nối chỉ lộ ra khi có người bấm thử.
- **File chạm tới**:
  - `apps/e2e/` *(mới)*
  - `.github/workflows/browser-test.yml` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Dựng cả hệ thống bằng `docker compose` với AI giả lập và mức RAM của `docker-compose.prod.yml`
  - [x] Một trình duyệt đi hết luồng: tải tài liệu → dàn ý → sửa slide, hình → trình chiếu hai màn hình → PowerPoint → lời đọc → video → link học sinh trên cỡ màn hình điện thoại → xóa bài
  - [x] Xóa bài xong thì file của bài trong MinIO cũng mất
  - [x] Video phải do renderer dựng, không phải FFmpeg dự phòng; ghi lại RAM cao nhất của từng dịch vụ
  - [ ] Review PR: Xem ảnh từng bước trong Artifacts, ghi lại chỗ nào giao diện khó hiểu

---

### `[PR-CORE-01]` Migration thêm chỉ mục vector `HNSW` cho bảng `material_sections` ✅
- **Labels**: `backend`, `P1`, `Size-S` (1h · ~70 dòng)
- **Blocked by**: `PR-CORE-02`
- **Nhánh Git**: `feat/pr-core-01-material-hnsw-index`
- **Giải thích bối cảnh & Lý do**:
  Bảng `material_sections` đã có cột `embedding Vector(1024)` trong PostgreSQL (`pgvector`), nhưng chưa được đánh chỉ mục `HNSW`. Khi kho học liệu tăng lên hàng chục nghìn mục, tìm kiếm `cosine_distance` sẽ quét tuần tự toàn bảng gây chậm bước soạn bài.
- **File chạm tới**:
  - `apps/api/app/domains/materials/models.py`
  - `apps/api/alembic/versions/0007_add_material_sections_hnsw.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Khai báo `Index("ix_material_sections_embedding_hnsw", "embedding", postgresql_using="hnsw", postgresql_with={"m": 16, "ef_construction": 64}, postgresql_ops={"embedding": "vector_cosine_ops"})` trong `MaterialSection`
  - [x] Tạo file migration Alembic nối tiếp bản mới nhất trong `alembic/versions/`, viết đủ cả `upgrade()` và `downgrade()`
  - [x] Test chạy `uv run alembic upgrade head`, `downgrade -1` và `upgrade head` lại thông suốt trên image `pgvector/pgvector:pg16`
  - [x] Review PR: Kiểm tra `down_revision` khớp chính xác với revision cuối cùng hiện tại trong thư mục `versions/`
  - [x] Tìm vector trong một tài liệu vẫn lọc `material_id` trước (CTE `MATERIALIZED` trong `indexer.py`), vì đi theo HNSW rồi mới lọc thì có thể trả thiếu mục. Truy vấn hiện nay lọc theo tài liệu trước nên chưa dùng chỉ mục HNSW
  - [x] Gộp vào `0007`: chỉ mục cho `lectures.curriculum_item_id`, `lectures.source_lecture_id`, `credit_transactions.lecture_job_id`, `lecture_jobs(user_id, kind, created_at)`; bộ đếm lượt tách bảng ở `users` và `curricula.extraction_started_at`

---

### `[PR-CORE-02]` Khóa chống hoàn tiền kép (`Idempotent Refund`) ở cả Database và `CreditService` ✅
- **Labels**: `backend`, `P0`, `Size-S` (1.5h · ~105 dòng)
- **Blocked by**: `PR-TEST-03`
- **Nhánh Git**: `fix/pr-core-02-idempotent-job-refund`
- **Giải thích bối cảnh & Lý do**:
  Khi một bài giảng thất bại, cả tiến trình worker chính và tiến trình quét dọn job treo (`PR-CORE-05`) đều có thể kích hoạt hoàn tiền. Đồng thời ở các chặng sau, một bài giảng có thể nhận hoàn tiền cho từng hình bị lỗi (`PR-PIPE-08`) độc lập với khoản hoàn tiền khi cả lần chạy lỗi. Cần khóa bằng `idempotency_key` duy nhất ở tầng PostgreSQL để chống hoàn trùng tuyệt đối mà vẫn hỗ trợ nhiều nghiệp vụ hoàn tiền khác nhau trên cùng một bài giảng.
- **File chạm tới**:
  - `apps/api/app/domains/credits/models.py`
  - `apps/api/app/domains/credits/service.py`
  - `apps/api/alembic/versions/0003_credit_tx_idempotency_key.py` *(mới)*
  - `apps/api/tests/test_credits.py`
- **Checklist triển khai & Review PR**:
  - [x] Thêm cột `idempotency_key: Mapped[str | None]` (`String(120)`, `nullable=True`, gắn Unique Index `uq_credit_transactions_idempotency_key`) vào bảng `credit_transactions`
  - [x] Mở rộng `CreditService.adjust_credits` và `refund_for_job` nhận `idempotency_key: str | None = None` (mặc định `refund_for_job` sinh khóa `f"job_fail_refund:{lecture_job_id}"`); sau khi `with_for_update()` dòng user, nếu đã tồn tại giao dịch mang `idempotency_key` đó thì trả về giao dịch cũ luôn (không cộng tiền lần 2)
  - [x] Viết thêm test gọi `refund_for_job` 2 lần liên tiếp và 2 lần song song cùng khóa → số dư chỉ tăng đúng 1 lần; nhưng truyền `idempotency_key` khác nhau (ví dụ `f"image_failed_refund:{job_id}"` và `f"job_fail_refund:{job_id}"`) trên cùng 1 job thì cả hai khoản hoàn hợp lệ đều được ghi nhận
  - [x] Review PR: Xác nhận các giao dịch cộng/trừ thủ công của Admin (`idempotency_key = NULL`) không bị chặn bởi Unique Index trên PostgreSQL

---

### `[PR-CORE-03]` Giới hạn tần suất gọi API (`RateLimiter` bằng Redis) chống spam & brute-force ✅
- **Labels**: `backend`, `P1`, `Size-M` (1.5h · ~130 dòng)
- **Blocked by**: `PR-TEST-02`
- **Nhánh Git**: `feat/pr-core-03-redis-rate-limiter`
- **Giải thích bối cảnh & Lý do**:
  Các API `/auth/login` (dò mật khẩu), `POST /packs/generate-draft` (miễn phí credit nhưng gọi LLM tự host) và các lệnh chạy AI của bài giảng (tạo job nặng) cần có bộ đếm giới hạn tốc độ gọi để bảo vệ tài nguyên VPS và GPU.
- **File chạm tới**:
  - `apps/api/app/core/rate_limit.py` *(mới)*
  - `apps/api/app/core/config.py`
  - `apps/api/app/domains/auth/router.py`
  - `apps/api/app/domains/lectures/router.py`
  - `docker-compose.prod.yml`
  - `apps/api/tests/test_rate_limit.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Viết dependency `rate_limit(scope, max_requests, window_seconds)` dùng bộ đếm nguyên tử `INCR` + `EXPIRE` trên Redis (có fallback bộ nhớ trong cho môi trường test không bật Redis)
  - [x] Gắn vào `POST /auth/login` (10 lần/phút theo IP thực của client từ `X-Forwarded-For` / `request.client.host`, đồng thời bật `--proxy-headers --forwarded-allow-ips="*"` cho `uvicorn` trong `docker-compose.prod.yml` để không nhận nhầm IP nội bộ của container `caddy`), `POST /packs/generate-draft` (8 lần/phút theo `user_id`) và các lệnh chạy AI của bài giảng: `/outline`, `/slides`, `/quick-create`, `/rewrite`, `/images`, `/narration`, `/narration/preview` (chỉ tính lượt đọc mới), `/videos` (tổng 10 lần/phút theo `user_id`), cùng `POST /curricula` khi có dùng AI
  - [x] Trả mã `429 Too Many Requests` kèm header `Retry-After` và thông báo tiếng Việt rõ ràng khi vượt ngưỡng
  - [x] Review PR: Với các route đã đăng nhập, bắt buộc tính giới hạn theo `user_id` thay vì IP để nhiều giáo viên cùng mạng Wi-Fi trường học không khóa nhầm nhau; với `/auth/login`, kiểm tra 2 IP `X-Forwarded-For` khác nhau có bộ đếm tách biệt

---

### `[PR-CORE-04]` Lưu Checkpoint bên trong từng lần chạy (`slides`, `video`) để Retry không gọi lại GPU ✅
- **Labels**: `backend`, `P1`, `Size-M` (2h · ~140 dòng)
- **Blocked by**: `PR-FLOW-07`
- **Nhánh Git**: `feat/pr-core-04-worker-step-checkpoints`
- **Giải thích bối cảnh & Lý do**:
  `PR-FLOW-04` và `PR-FLOW-07` đã tách soạn slide khỏi dựng video. Tuy vậy, bên trong một lần chạy, nếu tạo xong 4 hình hoặc đọc xong 6 đoạn âm thanh rồi mới gặp sự cố tạm thời, worker vẫn phải gọi lại FLUX và TTS từ đầu.
- **File chạm tới**:
  - `apps/api/app/workers/lecture_jobs.py`
  - `apps/api/tests/test_worker_checkpoints.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Trong lần chạy `slides`, lưu bản nháp vào `lecture_jobs.deck_snapshot` ngay khi soạn xong chữ; nếu chạy lại mà đã có bản nháp hợp lệ thì bỏ qua gọi LLM. Chỉ ghi sang `lectures.deck_json` khi cả lần chạy thành công
  - [x] Trong lần chạy `image`, lưu checkpoint sau từng hình và bỏ qua hình đã tạo xong trong chính lần chạy đó
  - [x] Trong vòng tạo giọng đọc (`voice_all_slides`), bỏ qua những slide có âm thanh khớp `audio_hash` hiện tại. Âm thanh đã nằm trong kho theo `audio_hash` nên không cần ghi thêm `deck_snapshot` trước khi gọi Remotion
  - [x] Viết test giả lập worker tắt lúc Remotion đang dựng ở lượt 1 và thành công ở lượt 2: xác nhận TTS chỉ chạy đúng 1 lần; làm tương tự với ImageGen trong lần chạy `image`
  - [x] Lỗi tạm thời thì tự chạy lại đúng một lần trước khi hoàn tiền, dùng tiếp phần đã lưu (quyết định 2026-12-25)
  - [x] Review PR: Khi bỏ qua bước sinh ảnh mới ở lần retry, đảm bảo vẫn tải lại byte ảnh qua `load_slide_images` để `render_slide_png` không bị thiếu hình

---

### `[PR-CORE-05]` Tiến trình Cron `reap_stale_jobs` tự động thu hồi & hoàn tiền Job bị treo cứng (`SIGKILL`) ✅
- **Labels**: `backend`, `P0`, `Size-S` (1.5h · ~110 dòng)
- **Blocked by**: `PR-FLOW-02`
- **Nhánh Git**: `feat/pr-core-05-stale-job-reaper`
- **Giải thích bối cảnh & Lý do**:
  Nếu container `worker` bị hệ điều hành giết đột ngột bởi `SIGKILL` (mã thoát 137 do cạn RAM hoặc sập máy chủ), khối `try...except` của Python không kịp chạy. Vì mỗi bài chỉ được có một lần chạy hoạt động, một lần chạy treo sẽ **khóa bài giảng vĩnh viễn** và người dùng không được hoàn credit. Do đó thẻ này phải xong trước khi gộp luồng mới vào `main`.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/router.py`
  - `apps/api/app/workers/lecture_jobs.py`
  - `apps/api/app/workers/settings.py`
  - `apps/api/tests/test_stale_job_reaper.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Trong `lectures/runs.py`, truyền mã định danh tất định `_job_id=f"run:{job.id}"` vào `arq_pool.enqueue_job(...)` cho mọi loại lần chạy để khóa Redis `arq:in-progress:*` luôn tra cứu được theo `job.id`
  - [x] Viết hàm `reap_stale_jobs(ctx)` tìm các `LectureJob` có `status` chưa kết thúc (`NOT IN ('completed', 'failed', 'cancelled')`) và `updated_at` cũ hơn 25 phút
  - [x] Bỏ qua lần chạy còn đang chờ trong hàng đợi (có trong `arq:queue`, chưa có khóa `arq:in-progress:run:{job.id}`); còn lại là worker đã chết, chuyển `status = FAILED`, ghi thông báo lỗi rõ ràng, bắn sự kiện SSE `failed`, và gọi `CreditService.refund_for_job` hoàn đúng `credit_cost` **của lần chạy đó**. Nội dung trong `lectures` giữ nguyên
  - [x] Đăng ký `arq.cron(reap_stale_jobs, minute={0, 5, 10, ..., 55})` (5 phút/lần) vào `WorkerSettings`
  - [x] Viết test tạo 1 lần chạy `slides` treo 30 phút, 1 lần chạy `video` treo 30 phút và 1 lần chạy mới 3 phút: hai lần chạy treo được thu hồi và hoàn đúng tiền của mình, slide của bài có video treo còn nguyên, lần chạy 3 phút giữ nguyên
  - [x] Review PR: Đảm bảo hàm `_update_progress` luôn chạm làm mới `job.updated_at` ở mỗi chặng để job dài hợp lệ không bị thu hồi nhầm

---

### `[PR-CORE-06]` Sửa lỗi API và Worker không khởi động được trong Docker (`themes.json`) ✅
- **Labels**: `backend`, `devops`, `P0`, `Size-S` (1h · ~50 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `fix/pr-core-06-container-theme-path`
- **Giải thích bối cảnh & Lý do**:
  `slide_spec.py` tìm `themes.json` bằng `parents[4]`. Trong container, file nằm ở `/app/app/media/` nên chỉ có 4 cấp cha và chương trình dừng với `IndexError: 4` ngay khi import. Vì vậy `make up` không dùng được.
- **File chạm tới**:
  - `apps/api/app/media/slide_spec.py`
  - `apps/api/tests/test_theme_loading.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Dò `themes.json` qua các thư mục cha có thật; không tìm thấy thì dùng `_FALLBACK_THEMES`
  - [x] Viết test cho cả hai trường hợp: chạy trong monorepo và chạy ở đường dẫn nông như container
  - [x] Chạy `make up` từ môi trường sạch, `GET /health` trả `200`
  - [ ] Worker nhận được job (thử khi có lần chạy đầu tiên ở `PR-FLOW-03`)

---

### `[PR-CORE-07]` Đổi mật khẩu thì hủy mọi phiên đăng nhập cũ
- **Labels**: `backend`, `frontend`, `P1`, `Size-M` (2h · ~150 dòng)
- **Blocked by**: `PR-FE-01`
- **Nhánh Git**: `feat/pr-core-07-revoke-sessions`
- **Giải thích bối cảnh & Lý do**:
  Token đăng nhập chỉ được kiểm tra chữ ký và hạn dùng. Đổi mật khẩu không vô hiệu token đã cấp, và mỗi lần làm mới lại được thêm 14 ngày, nên ai lấy được token vẫn vào được mãi, trừ khi Admin khóa tài khoản.
- **File chạm tới**:
  - `apps/api/app/domains/auth/` (`models.py`, `service.py`, `deps.py`, `router.py`) & `apps/api/app/core/security.py`
  - `apps/api/app/admin/views.py`
  - `apps/api/alembic/versions/` *(migration mới, lấy số kế tiếp lúc bắt đầu làm)*
  - `apps/api/tests/test_auth.py` & `apps/web/src/lib/auth.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Thêm số phiên bản phiên vào `users` và vào cả access token lẫn refresh token; số trong token khác số của user thì trả `401`
  - [x] Mọi đường đổi mật khẩu (API Admin, trang `/admin`) đều tăng số này; phiên đang mở ở `/admin` của tài khoản đó cũng bị thoát
  - [x] Thêm nút **Đăng xuất khỏi mọi thiết bị**; đăng xuất thường chỉ thoát máy đang dùng
  - [x] Token cấp trước khi có thẻ này: thiếu `ver` được coi là `0`, dùng bình thường cho đến khi đổi mật khẩu hoặc gọi `POST /auth/logout-all`
  - [x] Viết test: đổi mật khẩu thì access token và refresh token cũ đều nhận `401`, token mới dùng được, tài khoản khác không bị ảnh hưởng

---

## Track 2: Nâng Cấp Pipeline Tài Liệu, Xuất File & Quản Lý Media (17 Thẻ)

### `[PR-PIPE-01]` Bộ định tuyến độ phức tạp trang PDF (`Page Complexity Router`) cho PDF 2 cột & Công thức
- **Labels**: `backend`, `P1`, `Size-M` (2h · ~140 dòng)
- **Blocked by**: `PR-TEST-04`
- **Nhánh Git**: `feat/pr-pipe-01-pdf-complexity-router`
- **Giải thích bối cảnh & Lý do**:
  Hàm `_parse_pdf_hybrid` trong `app/domains/materials/parser.py` trước đây chỉ gửi trang PDF đi quét Vision OCR khi trang có `< 50 ký tự`. Với bài báo khoa học 2 cột (IEEE/ACM) hoặc giáo trình Toán bị vỡ bảng mã font (`\ufffd`), PyMuPDF vẫn bóc ra hàng nghìn ký tự nhưng dòng cột trái bị nối nhầm sang cột phải và công thức biến thành ký tự rác.
- **File chạm tới**:
  - `apps/api/app/domains/materials/parser.py`
  - `apps/api/tests/test_pdf_ocr_routing.py`
- **Checklist triển khai & Review PR**:
  - [x] Viết hàm `_needs_vision_ocr(page: fitz.Page, text: str) -> bool` phát hiện 3 trường hợp: (1) ít hơn `OCR_MIN_CHARS_PER_PAGE` ký tự, (2) xuất hiện ký tự vỡ font `\ufffd` / mật độ ký tự lạ cao, (3) hai cột bị trộn dòng: xét từng dòng của `page.get_text("dict")` theo thứ tự đọc. Chỉ gửi trang hai cột khi dòng bị trộn, trang đọc đúng thứ tự thì giữ lớp chữ
  - [x] Khi phát hiện trang phức tạp (và tổng số trang quét chưa vượt trần `settings.OCR_MAX_PAGES`), kết xuất trang đó ra PNG 150 DPI gửi qua `OCRService` để lấy Markdown + LaTeX chuẩn
  - [x] Bổ sung unit test cho cả 3 trường hợp: PDF 1 cột sạch (không gọi OCR), PDF 2 cột bị trộn dòng (gọi OCR) và PDF chứa `\ufffd` (gọi OCR)
  - [x] Review PR: Giữ nguyên chặn trần `OCR_MAX_PAGES` để bảo vệ chi phí GPU khi người dùng upload sách dài hàng trăm trang
  - [ ] Thử ngưỡng nhận diện (đầu `materials/parser.py`) trên sách thật, bài báo hai cột thật
- **Giới hạn đã biết**: vị trí hình gốc trong trang tính theo lớp chữ, còn mục của trang gửi OCR lấy từ kết quả OCR, nên hình ở trang đó có thể gắn vào mục khác của cùng trang. Trang đã đủ chữ chỉ chờ OCR tối đa 60 giây, nên lúc GPU khởi động lâu trang bị trộn có thể vẫn giữ chữ gốc. Đoạn hai cột quá ngắn (dưới 8 câu bị cắt) không được nhận ra.

---

### `[PR-PIPE-02]` Chuyển bước quét OCR sách PDF scan dày sang chạy nền trên ARQ Worker ✅
- **Labels**: `backend`, `P1`, `Size-L` (2.5h · ~210 dòng)
- **Blocked by**: `PR-PIPE-01`
- **Nhánh Git**: `feat/pr-pipe-02-async-material-ocr`
- **Giải thích bối cảnh & Lý do**:
  Upload tập PDF scan 20–30 trang qua GPU thật tốn 35–60 giây. Nếu giữ xử lý đồng bộ trong request `POST /api/v1/materials/upload`, trình duyệt hoặc reverse proxy sẽ cắt timeout trước khi quét xong.
- **File chạm tới**:
  - `apps/api/app/domains/materials/models.py` & `schemas.py`
  - `apps/api/alembic/versions/0010_material_indexing_status.py` *(mới)*
  - `apps/api/app/domains/materials/router.py`
  - `apps/api/app/domains/materials/indexing.py` & `reading.py` *(mới)*
  - `apps/api/app/workers/materials.py` *(mới)*, `reaper.py` & `settings.py`
  - `packages/design-system/src/types/api.ts` & `apps/web/src/lib/api/materials.ts`
  - `apps/web/src/features/create-lecture/` (`MaterialReading.tsx`, `use-material-polling.ts`, `NewLecture.tsx`) & `lecture-workspace/PrepareStep.tsx`
  - `apps/api/tests/test_material_indexing.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Thêm cột `indexing_status` (`ready` | `processing` | `failed`, `server_default="ready"`) và `indexing_error` vào bảng `learning_materials` (đồng bộ sang kiểu `Material` trong `types/api.ts`)
  - [x] Trong `POST /materials/upload` và `POST /materials/{id}/pages`: với file văn bản thường hoặc PDF cần OCR `<= 3` trang thì xử lý ngay trả `indexing_status="ready"`; với PDF cần OCR `> 3` trang thì lưu file lên storage, đẩy job `index_material_job` sang ARQ và trả ngay trong <1 giây với `indexing_status="processing"`
  - [x] Áp dụng cùng cách cho file chương trình dạy (`PR-FLOW-12`, đã chạy nền sẵn bằng trạng thái `extracting`) và bộ nhiều ảnh chụp trang sách (`> 3` ảnh). Mở thêm `GET /api/v1/materials/{material_id}` để tra cứu trạng thái, chặn `POST /lectures/{id}/outline` và `/quick-create` trả `409 Conflict` nếu tài liệu nguồn đang `processing`, hoặc `failed` mà các trang của bài chưa đọc xong; bản nháp `draft` đã được lưu trong DB ngay từ đầu nên đóng trang không mất dữ liệu, còn màn hình đang mở thì polling nhẹ `GET /materials/{id}` (2 giây/lần) chờ `"ready"` rồi tự nối sang đề xuất dàn ý
  - [x] Viết test kiểm tra luồng PDF nhiều trang scan chuyển từ `processing` → `ready` sau khi worker chạy xong
  - [x] Review PR: Kiểm tra kỹ `server_default="ready"` trong file migration để toàn bộ học liệu cũ đã có trong DB tiếp tục dùng được ngay
  - [x] Mục M2 của lần review 23/12: chặn số mục, số chặng và độ dài văn bản trước khi gọi LLM; giới hạn tần suất tải và đọc tài liệu

---

### `[PR-PIPE-03]` Soạn và Kiểm tra chéo song song nhiều chương trong `LectureComposer` ✅
- **Labels**: `backend`, `P1`, `Size-L`
- **Blocked by**: `PR-FLOW-04`
- **Nhánh Git**: `perf/pr-pipe-03-parallel-chapter-compose`
- **Giải thích bối cảnh & Lý do**:
  Sau khi `CurriculumArchitect` chia bài học thành các chương độc lập gắn mã `sec_XX`, hiện `LectureComposer.compose` (`app/domains/lectures/composer.py`) chạy vòng `for` tuần tự từng chương, khiến bài giảng 4 chương phải chờ tuần tự 8–12 lượt gọi LLM.
  Thẻ này cũng bỏ số slide định trước (gợi ý 5–20, tối đa 30): mỗi phần được xây dần theo vòng lặp tới khi đủ nội dung.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/composer.py`
  - `apps/api/app/domains/lectures/outline_rules.py`, `schemas.py`, `routes_lecture.py`, `routes_outline.py`
  - `apps/api/app/core/config.py`
  - `apps/api/tests/test_composer_parallel.py`, `test_composer_loop.py`, `test_composer_polish.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Đọc trước văn bản nguồn `sec_XX` của từng chương từ `AsyncSession` ra bộ nhớ trước khi chạy song song (tránh dùng chung 1 `AsyncSession` SQLAlchemy trong nhiều coroutine đồng thời!)
  - [x] Soạn các phần song song bằng `asyncio` task có khóa `asyncio.Semaphore(settings.AGENT_CHAPTER_BATCH_SIZE)`
  - [x] Sắp xếp lại kết quả theo `chapter_index` tăng dần, ghép mảng slide và đánh lại `slide_number` liên tục từ `1..N`
  - [x] Viết unit test giả lập chương 1 xử lý chậm hơn chương 2, xác nhận slide đầu ra vẫn giữ đúng thứ tự chương 1 rồi tới chương 2 với `slide_number = 1, 2, 3...`
  - [x] Soạn từng phần theo vòng lặp: mỗi lượt viết tiếp vài slide dựa trên slide đã có, dừng khi đủ, khi không thêm được gì hoặc khi chạm `MAX_DECK_SLIDES`
  - [x] Bước đối chiếu xét thêm phần đã dạy đủ chưa; chỉ thay hoặc chèn slide cần sửa, tài liệu không có thì báo chứ không bịa
  - [x] Soạn xong thì AI đọc lại cả bài và tinh chỉnh (ý trùng, thuật ngữ, chỗ nối, tổng kết); phần bị sửa được đối chiếu lại, kém hơn thì giữ bản cũ
  - [x] `slide_count` và `target_slide_count` để trống được; giáo viên đặt số thì soạn đúng số đó
  - [x] Review PR: Soi kỹ việc không gọi truy vấn trên cùng `db: AsyncSession` bên trong `asyncio.gather`

---

### `[PR-PIPE-04]` Hỗ trợ `json_schema` Strict Output (XGrammar) & Tự sửa lỗi JSON 1 lần trong `LectureComposer` ✅
- **Labels**: `backend`, `P1`, `Size-S` (1.5h · ~110 dòng)
- **Blocked by**: `PR-PIPE-03`
- **Nhánh Git**: `feat/pr-pipe-04-strict-json-and-retry`
- **Giải thích bối cảnh & Lý do**:
  Model suy luận như Qwen4 sinh khối `<think>...</think>` trước khi trả JSON. Nếu chưa bật XGrammar hoặc gặp 1 lần trượt dấu ngoặc/thiếu trường nhỏ, Pydantic `model_validate_json` sẽ văng lỗi hủy luôn cả bài giảng.
- **File chạm tới**:
  - `apps/api/app/core/config.py`
  - `apps/api/app/domains/lectures/composer.py`
  - `apps/api/tests/test_composer_json_retry.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Thêm cấu hình `LLM_STRUCTURED_OUTPUT_MODE` (`"json_object"` mặc định, hoặc `"json_schema"` khi chạy với vLLM bật XGrammar)
  - [x] Gom logic gọi LLM có cấu trúc vào hàm `_call_structured_llm`: tự lọc sạch thẻ `<think>...</think>` và khung ```` ```json ```` trước khi đưa vào Pydantic validate. Dùng cho dàn ý, soạn slide và đối chiếu; đọc lại cả bài, sửa thông số hình và viết lời đọc giữ cách xử lý lỗi riêng
  - [x] Nếu lần đầu gặp `ValidationError` hoặc `JSONDecodeError`, tự động gửi lại 1 yêu cầu sửa ngắn kèm nội dung lỗi của Pydantic ở `temperature=0.0`
  - [x] Viết unit test: lượt 1 trả JSON thiếu trường bắt buộc + thẻ `<think>`, lượt 2 trả JSON hợp lệ → hàm trả về model thành công
  - [x] Review PR: Giới hạn đúng 1 lần retry sửa lỗi JSON để không bị lặp tốn token nếu model cấu hình sai hoàn toàn

---

### `[PR-PIPE-05]` Cache thông minh Giọng đọc TTS theo mã băm `audio_hash` khi xuất lại bài giảng
- **Labels**: `backend`, `design-system`, `P1`, `Size-S` (1.5h · ~115 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `perf/pr-pipe-05-tts-rerender-hash-cache`
- **Giải thích bối cảnh & Lý do**:
  Khi giáo viên sửa 1 chữ ở Slide 2 trong `SlideStudio` rồi bấm *Lưu & Cập nhật bản xuất*, hàm `rerender_lecture_job` hiện gọi TTS đọc lại toàn bộ 10 slide — gây tốn tiền GPU và kéo dài thời gian chờ gấp nhiều lần.
- **File chạm tới**:
  - `packages/design-system/src/types/slide.ts`
  - `apps/api/app/media/slide_spec.py`
  - `apps/api/app/workers/lecture_jobs.py`
  - `apps/api/tests/test_tts_rerender_cache.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [ ] Thêm trường tùy chọn `audio_hash?: string | null` vào `SlideSpec` ở cả TypeScript và Python Pydantic
  - [ ] Viết hàm tính mã băm `_compute_audio_hash(narration_script, voice, speech_rate)` (SHA-256 rút gọn 16 ký tự)
  - [ ] Trong `_synthesize_all_slides`, nếu `slide.audio_url` đã có, `slide.audio_hash` khớp với mã băm hiện tại và tải lại được byte audio từ kho lưu trữ → tái sử dụng ngay, không gọi `tts.synthesize`
  - [ ] Viết test bộ bài giảng 4 slide, chỉ sửa lời thuyết minh Slide 3 rồi chạy `rerender_lecture_job` → mock `tts.synthesize` chỉ chạy đúng 1 lần cho Slide 3
  - [ ] Review PR: Đảm bảo mã băm bao gồm cả `voice` và `speech_rate` để khi giáo viên đổi giọng đọc hoặc tốc độ đọc thì toàn bộ slide được cập nhật đúng

---

### `[PR-PIPE-06]` Bộ lọc chuẩn hóa Ký hiệu Toán, Phần trăm & Markdown trước khi đọc TTS ✅
- **Labels**: `backend`, `P1`, `Size-S` (1.5h · ~140 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `feat/pr-pipe-06-tts-text-normalizer`
- **Giải thích bối cảnh & Lý do**:
  Dù prompt đã dặn viết câu tự nhiên, đôi khi AI hoặc chính giáo viên lúc sửa tay vẫn gõ `20%`, `>= 5`, `O(n^2)` hoặc dấu nhấn `**từ khóa**` vào ô lời đọc khiến bộ TTS tiếng Việt đọc vấp hoặc bỏ chữ.
- **File chạm tới**:
  - `apps/api/app/media/tts_normalizer.py` *(mới)*
  - `apps/api/app/media/tts.py`
  - `apps/api/tests/test_tts_normalizer.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Viết hàm `normalize_for_tts(text: str, language: str = "vi") -> str` xóa ký tự trang trí Markdown (`**`, `__`, `` ` ``, `#`)
  - [x] Khi `language == "vi"`, đổi ký hiệu gõ bằng bàn phím mà bộ đọc `sea-g2p` đọc sai sang ký hiệu nó đọc đúng: `>=` → `≥`, `<=` → `≤`, `!=` → `≠`, `=>` → `⇒`, `<=>` → `⇔`. Giữ nguyên `%`, `²`, `m²`, công thức vì `sea-g2p` đã đọc đúng
  - [x] Không đoán cách đọc phụ thuộc ngữ cảnh (`→` là "suy ra", "tạo thành" hay "tiến tới"): việc này do LLM viết trong `PR-FLOW-06`
  - [x] Tích hợp vào đầu hàm `TTSService.synthesize` trong `app/media/tts.py`
  - [x] Viết bảng unit test kiểm tra 15 mẫu câu chứa thuật ngữ Toán, CNTT, Kinh tế và từ ghép có gạch ngang
  - [x] Review PR: Đảm bảo từ ghép có dấu gạch nối như `self-attention`, `e-learning`, `Toán - Lý` không bị biến nhầm dấu `-` thành chữ `"trừ"`

---

### `[PR-PIPE-07]` Bộ xuất file PowerPoint `.pptx` màn hình rộng 16:9 kèm Speaker Notes ✅
- **Labels**: `backend`, `P0`, `Size-L` (2.5h · ~240 dòng)
- **Blocked by**: `PR-FLOW-05`
- **Nhánh Git**: `feat/pr-pipe-07-pptx-exporter`
- **Giải thích bối cảnh & Lý do**:
  Đứng lớp là mục đích chính của người dùng, nên PowerPoint là đầu ra quan trọng nhất. Giáo viên dạy tại phòng học không có mạng ổn định rất cần tải bài giảng về dưới dạng file `.pptx` chuẩn 16:9 có thể mở và chỉnh sửa trực tiếp trên PowerPoint / LibreOffice Impress. Gói `python-pptx` đã có sẵn trong `pyproject.toml`.
- **File chạm tới**:
  - `apps/api/app/media/pptx_exporter.py` *(mới)*
  - `apps/api/app/domains/lectures/router.py`
  - `apps/api/tests/test_pptx_export.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Tạo class `PPTXExporter` dựng file Widescreen 16:9 (`13.333 × 7.5 in`), áp đúng mã màu HEX từ `deck.theme` (nền, thanh màu nhấn trên cùng, màu chữ chính/phụ)
  - [x] Khung chờ hình thành ô giữ chỗ hình (picture placeholder) thật của PowerPoint: bấm vào chèn được, không hiện khi chiếu
  - [x] Dựng đủ cả 8 bố cục: `title`, `bullets`, `two_column` (2 cột cân đối), `formula_walkthrough` (**xuất công thức Toán thành ảnh PNG sắc nét** nhúng vào slide, kèm mã LaTeX gốc ở phần Notes), `code_walkthrough` (khung nền tối font monospace), `image_split` / `visual_focus` (nhúng ảnh của slide; nếu `visual_focus` không có hình thì dàn thẻ chữ cân đối) và `summary`, kèm dòng trích dẫn nguồn ở chân trang
  - [x] Chỉ đổ `speaker_notes` (không đổ lời đọc video) vào khung `notes_slide` của PowerPoint để hỗ trợ chế độ Presenter View khi đứng lớp
  - [x] Mở endpoint `GET /api/v1/lectures/{lecture_id}/export.pptx` kiểm tra quyền sở hữu bài giảng và trả header `Content-Disposition: attachment`
  - [x] Review PR: Trong test phải đọc ngược lại byte trả về bằng `pptx.Presentation(BytesIO(...))` để khẳng định file không bị lỗi cấu trúc XML và giữ đủ tiếng Việt có dấu

---

### `[PR-PIPE-08]` Thêm hình vào khung chờ: tạo bằng AI hoặc tải hình của giáo viên ✅
- **Labels**: `backend`, `P1`, `Size-L` (2.5h · ~230 dòng)
- **Blocked by**: `PR-FLOW-05`
- **Nhánh Git**: `feat/pr-pipe-08-slide-images`
- **Giải thích bối cảnh & Lý do**:
  Lần chạy `slides` không gọi model sinh ảnh. Chỗ thiếu hình là khung chờ, giáo viên tạo bằng AI hoặc tự tải hình lên. Endpoint này cũng là điểm nối để gắn Kho Visual Element ở Track 5.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/schemas.py` & `router.py`
  - `apps/api/app/workers/lecture_jobs.py`
  - `packages/design-system/src/components/SlideCanvas.tsx`
  - `apps/api/tests/test_slide_images.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `POST /lectures/{id}/images` nhận danh sách `slide_id` kèm gợi ý đã sửa, chạy qua `start_run` với `kind = image`, thu 2 credit mỗi hình
  - [x] Hình nào lỗi thì hoàn đúng hình đó với khóa `image_failed_refund:{job_id}`; lỗi tất cả thì lần chạy `failed` và chỉ hoàn theo `job_fail_refund`
  - [x] `PUT /lectures/{id}/slides/{slide_id}/image` nhận file tải lên (luôn riêng tư) hoặc ID hình có sẵn; kiểm tra loại file thật, dung lượng và kích thước, lưu lại thành ảnh mới để bỏ metadata; **không nhận URL**; thêm `DELETE /lectures/{id}/slides/{slide_id}/image` để gỡ hình (và xóa `figure` nếu có) về lại khung chờ hình
  - [x] `SlideCanvas` chỉ vẽ khung xám ở chế độ soạn; trình chiếu và video ẩn khung và dàn lại chữ (với `visual_focus` không có hình thì tự dàn các ô chú thích thành thẻ nội dung cân đối). `PR-PIPE-07` dùng ô giữ chỗ hình của PowerPoint
  - [x] Tên file có mã hash để trình duyệt không dùng ảnh cũ; file ảnh còn được `deck_previous_json` dùng thì không xóa
  - [x] Viết test: 3 hình lỗi 1 thì trừ thực 4 credit; bấm đúp chỉ trừ một lần; tải hình của mình không tốn credit; file giả đuôi ảnh trả `422`
  - [x] Review PR: Hình AI luôn có nhãn trong trình sửa slide

---

### `[PR-PIPE-09]` API Xóa Bài giảng & Học liệu kèm dọn sạch file trên Cloudflare R2 / MinIO ✅
- **Labels**: `backend`, `P2`, `Size-M` (1.5h · ~150 dòng)
- **Blocked by**: `PR-TEST-04`, `PR-FLOW-01`
- **Nhánh Git**: `feat/pr-pipe-09-storage-delete-cleanup`
- **Giải thích bối cảnh & Lý do**:
  `StorageProvider` (`app/core/storage.py`) hiện mới chỉ có hàm upload chứ chưa có hàm xóa file theo thư mục. Khi người dùng muốn xóa các bài giảng nháp/cũ, cần dọn sạch cả bản ghi DB lẫn các file MP4/WAV/PNG trên R2/MinIO để tiết kiệm dung lượng lưu trữ.
- **File chạm tới**:
  - `apps/api/app/core/storage.py`
  - `apps/api/app/domains/cleanup.py`, `apps/api/app/workers/cleanup.py` *(mới)*
  - `apps/api/app/domains/lectures/deletion.py` *(mới)* & `routes_lecture.py`
  - `apps/api/app/domains/materials/router.py`
  - `apps/api/app/domains/curricula/service.py`
  - `apps/api/alembic/versions/0009_deleted_run_counts.py` *(mới)*
  - `apps/api/tests/test_cleanup_delete.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Bổ sung `delete_key(key)` và `delete_prefix(prefix)` vào `StorageProvider` (`S3StorageProvider` xóa theo lô S3; `LocalStorageProvider` xóa thư mục con an toàn chống `..` path traversal)
  - [x] Thêm `DELETE /api/v1/lectures/{lecture_id}`: chặn `409 Conflict` nếu bài có lần chạy đang hoạt động; nếu không thì xóa `Lecture` cùng các lần chạy và gọi `delete_prefix(f"lectures/{lecture_id}/")` ở kho công khai và `delete_prefix(video_folder(lecture_id))` (`lectures/video_files.py`) ở kho riêng tư
  - [x] Thêm `DELETE /api/v1/materials/{material_id}`: chặn `409` nếu vẫn còn bài giảng tham chiếu tới học liệu đó; nếu không còn thì xóa bản ghi, file gốc ở kho riêng tư và hình lấy từ tài liệu ở kho công khai
  - [x] Viết test xác nhận sau khi xóa bài giảng, file trên storage biến mất nhưng dòng lịch sử giao dịch trong `credit_transactions` vẫn giữ nguyên (`lecture_job_id = NULL`)
  - [x] Xóa bài không lấy lại được lượt miễn phí trong ngày (bộ đếm `deleted_*` ở bảng `users`)
  - [x] Dọn file gốc khi xóa chương trình dạy, hoặc khi thu phí tách bảng thất bại
  - [x] Review PR: Kiểm tra khóa ngoại `credit_transactions.lecture_job_id` dùng `ondelete="SET NULL"` để sổ cái tài chính không bao giờ bị xóa mất dòng lịch sử

---

### `[PR-PIPE-10]` Giữ hình gốc trong tài liệu ✅
- **Labels**: `backend`, `P1`, `Size-L` (2.5h · ~240 dòng)
- **Blocked by**: `PR-TEST-04`, `PR-FLOW-04`
- **Nhánh Git**: `feat/pr-pipe-10-source-images`
- **Giải thích bối cảnh & Lý do**:
  Bộ đọc file hiện chỉ lấy chữ. Sơ đồ và đồ thị trong sách bị mất, trong khi hình AI dễ sai với môn khoa học.
- **File chạm tới**:
  - `apps/api/app/domains/materials/parser.py` & `models.py` & `schemas.py`
  - `apps/api/alembic/versions/0006_material_images.py` *(mới)*
  - `apps/api/app/domains/lectures/composer.py`
  - `apps/api/tests/test_material_images.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Lấy hình từ PDF, DOCX và PPTX; bỏ logo, hình lặp và hình quá nhỏ; gắn với mục `sec_XX` gần nhất
  - [x] Lưu vào `material_images` và cho AI chọn hình theo ID khi soạn slide; thiếu hình phù hợp thì để khung chờ kèm `image_prompt` và `image_hint`
  - [x] File DOCX/PPTX/PDF hỏng trả `422` với lý do rõ ràng thay vì `500`; loại ký tự NUL khỏi văn bản
  - [x] Chia nhỏ mục dài hơn 3.000 ký tự kể cả khi không có dòng trống
  - [x] Review PR: Hình gốc chỉ xuất hiện trong bài giảng của chủ học liệu

---

### `[PR-PIPE-11]` Khung vẽ hình khoa học bằng TikZ, đồ thị hàm số và bảng biến thiên ✅
- **Labels**: `backend`, `design-system`, `devops`, `P1`, `Size-L` (2.5h · ~290 dòng)
- **Blocked by**: `PR-FLOW-04`
- **Nhánh Git**: `feat/pr-pipe-11-figure-core`
- **Giải thích bối cảnh & Lý do**:
  Model sinh ảnh dễ vẽ sai hình khoa học. AI chỉ điền thông số, SymPy tính, TikZ vẽ. Thiết kế ở mục 6 của [04](04-subject-design-and-element-library.md).
- **File chạm tới**:
  - `apps/api/app/media/figures/__init__.py`, `spec.py`, `expression.py`, `renderer.py`, `functions.py` *(mới)*
  - `apps/api/app/media/figures/templates/function_graph.tex`, `variation_table.tex` *(mới)*
  - `apps/api/app/media/slide_spec.py` & `packages/design-system/src/types/figure.ts`, `slide.ts`
  - `apps/api/pyproject.toml` & `apps/api/Dockerfile`
  - `apps/api/tests/test_figures_core.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Khai báo `figure` (union theo `kind`) và `image_source = "drawn"` ở cả Python và TypeScript; bài cũ không có `figure` vẫn đọc được
  - [x] Cài Tectonic vào ảnh Docker với phiên bản và mã kiểm tra cố định; build vẽ sẵn mọi mẫu để nạp bộ nhớ đệm; lúc chạy dùng `--only-cached --untrusted`
  - [x] `render_figure(figure)` điền mẫu, chạy trong tiến trình riêng ở thư mục tạm với biến môi trường rỗng và giới hạn thời gian, đổi PDF sang PNG nền trắng bằng PyMuPDF; tên file là mã băm của thông số và phiên bản bộ vẽ
  - [x] Hàm thoát ký tự đặc biệt của LaTeX dùng cho **mọi** nhãn; bộ phân tích biểu thức theo danh sách phép toán cho phép
  - [x] `function_graph` nhận dãy điểm do Python tính và ngắt nét ở điểm không xác định; `variation_table` lấy nghiệm, dấu, giới hạn từ SymPy. SymPy không giải được thì từ chối, không đoán
  - [x] Viết test: `__import__('os')` và `9**9**9` bị từ chối; nhãn `\input{/etc/hostname}` chỉ hiện thành chữ; `1/x` không có nét nối qua x = 0; y = x³ − 3x + 1 có cực đại 3 tại −1 và cực tiểu −1 tại 1
  - [ ] Review PR: Ngắt mạng vẫn vẽ được trong container Docker, nhãn tiếng Việt đủ dấu; ghi dung lượng ảnh Docker tăng thêm

---

### `[PR-PIPE-12]` Hình học phẳng, hình không gian và biểu đồ số liệu ✅
- **Labels**: `backend`, `P1`, `Size-L` (2.5h · ~270 dòng)
- **Blocked by**: `PR-PIPE-11`
- **Nhánh Git**: `feat/pr-pipe-12-geometry-charts`
- **Giải thích bối cảnh & Lý do**:
  Python tính trước mọi tọa độ của hình phẳng và biểu đồ, mẫu TikZ chỉ việc vẽ. Hình không gian không có gói tự tính nét khuất, nên mỗi khối là một mẫu có sẵn góc nhìn.
- **File chạm tới**:
  - `apps/api/app/media/figures/templates/geometry_2d.tex`, `solid_geometry.tex`, `data_chart.tex` *(mới)*
  - `apps/api/app/media/figures/geometry.py` *(mới)* & `spec.py`
  - `apps/api/tests/test_figures_geometry.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `geometry_2d`: tam giác, tứ giác, đường tròn nội và ngoại tiếp, đường cao, trung tuyến; ký hiệu trái với tọa độ thì từ chối
  - [x] `solid_geometry`: chóp tam giác và tứ giác, lăng trụ, hộp, nón, trụ, cầu; cạnh khuất vẽ nét đứt
  - [x] `data_chart`: cột, đường, quạt; số nhãn phải bằng số giá trị
  - [x] Nhãn đặt ra phía ngoài hình để không đè lên cạnh
  - [x] Viết test: chân đường cao và tâm đường tròn ngoại tiếp đúng với đáp án; ba điểm thẳng hàng bị từ chối
  - [ ] Review PR: Người dạy Toán xem ảnh mẫu của từng khối, chú ý nét khuất

---

### `[PR-PIPE-13]` Sơ đồ lực, thấu kính, mạch điện, phân tử và bảng tuần hoàn ✅
- **Labels**: `backend`, `P1`, `Size-L` (2.5h · ~290 dòng)
- **Blocked by**: `PR-PIPE-11`
- **Nhánh Git**: `feat/pr-pipe-13-physics-chemistry`
- **Giải thích bối cảnh & Lý do**:
  CircuiTikZ và chemfig là gói chuyên dụng cho mạch điện và phân tử. Sơ đồ lực và thấu kính chỉ cần vài công thức lớp 10–11, dự án tự tính.
- **File chạm tới**:
  - `apps/api/app/media/figures/templates/force_diagram.tex`, `lens_ray.tex`, `circuit.tex`, `molecule.tex`, `periodic_table.tex` *(mới)*
  - `apps/api/app/media/figures/physics.py`, `data/molecules.json`, `data/elements.json` *(mới)* & `spec.py`
  - `apps/api/tests/test_figures_science.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] `force_diagram`: mặt ngang, mặt nghiêng, dây treo; tính hướng lực và trạng thái trượt hay đứng yên từ góc, khối lượng, ma sát
  - [x] `lens_ray`: thấu kính hội tụ và phân kỳ; ảnh ảo vẽ nét đứt; vật nằm đúng tiêu điểm thì vẽ tia ló song song
  - [x] `circuit`: nguồn, điện trở, tụ, bóng đèn, công tắc, ampe kế, vôn kế; nối tiếp và song song lồng nhau tối đa 2 tầng; chữ A và V trên đồng hồ luôn đứng thẳng
  - [x] `molecule`: chỉ chọn theo tên trong `molecules.json`, mỗi chất có mã chemfig đã kiểm tra; chất ngoài danh sách thì để khung chờ hình
  - [x] `periodic_table`: 118 nguyên tố, tên nhóm bằng tiếng Việt, tô nổi được nguyên tố
  - [x] Viết test: phản lực vuông góc với mặt nghiêng; f = 2, d = 3 cho ảnh thật ở 6, cao gấp 2 lần và ngược chiều; chất lạ bị từ chối
  - [ ] Review PR: Người dạy Lý và Hóa xem ảnh mẫu và duyệt danh sách chất

---

### `[PR-PIPE-14]` AI chọn hình khoa học khi soạn slide và API sửa thông số ✅
- **Labels**: `backend`, `P1`, `Size-L` (2.5h · ~230 dòng)
- **Blocked by**: `PR-PIPE-10`, `PR-PIPE-12`, `PR-PIPE-13`, `PR-FLOW-05`, `PR-FLOW-13`
- **Nhánh Git**: `feat/pr-pipe-14-figure-composer`
- **Giải thích bối cảnh & Lý do**:
  Nối bộ vẽ vào luồng soạn slide theo thứ tự: hình trong tài liệu, hình vẽ từ thông số, kho hình, rồi khung chờ.
- **File chạm tới**:
  - `apps/api/app/domains/lectures/composer.py` & `routes_slides.py` & `schemas.py`
  - `apps/api/app/domains/lectures/standards/defaults.json`
  - `apps/api/app/workers/runs/slides.py` & `image.py`
  - `apps/api/tests/test_figure_flow.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Thêm `figure_kinds` vào tiêu chuẩn gói môn; prompt chỉ liệt kê các loại gói đó cho phép
  - [x] Lần chạy `slides` vẽ các `figure`; thông số sai thì AI được sửa một lần, vẫn sai thì để khung chờ, lần chạy không lỗi
  - [x] Bước kiểm tra chéo nhận thông số hình; số liệu không có trong tài liệu thì `needs_review` kèm lý do
  - [x] `PUT /lectures/{id}/slides/{slide_id}/figure` vẽ lại ngay, kiểm tra `content_version` và khóa sửa, không trừ credit; lỗi `422` ghi tên trường; thông số đổi làm đổi `narration_source_hash` để báo xem lại lời đọc của slide đó
  - [x] Thay bằng hình khác hoặc gỡ hình thì xóa `figure`; đổi bảng màu slide thì không vẽ lại
  - [x] Viết test: tài liệu có hình phù hợp thì không vẽ thêm; sửa góc 30 thành 45 thì hình đổi, số dư không đổi và lời đọc của slide đó được đánh dấu cần xem lại
  - [ ] Review PR: Soạn thử một bài Toán, một bài Lý, một bài Hóa bằng model thật và ghi tỷ lệ thông số đúng

---

### `[PR-PIPE-15]` Chuyển hình trong bài và file lời đọc sang kho riêng tư
- **Labels**: `backend`, `frontend`, `P1`, `Size-L` (3h · ~250 dòng)
- **Blocked by**: `PR-FLOW-08`, `PR-PIPE-09`
- **Nhánh Git**: `feat/pr-pipe-15-private-lecture-media`
- **Giải thích bối cảnh & Lý do**:
  `PR-FLOW-08` đã đưa video và tài liệu gốc vào bucket riêng tư. Hình cắt từ tài liệu, hình trên slide và file lời đọc vẫn ở bucket công khai: ai có địa chỉ là mở được, kể cả khi giáo viên không chia sẻ bài. Cần xong trước khi có người dùng thật.
- **File chạm tới**:
  - `apps/api/app/media/slide_urls.py` & `apps/api/app/domains/lectures/` (`narration.py`, `slide_images.py`, `source_images.py`, `routes_slides.py`)
  - `apps/api/app/domains/materials/router.py` & `apps/api/app/workers/runs/video.py`
  - `apps/web/src/features/slide-studio/` & `apps/web/src/features/video-branch/`
  - `spec/08-local-dev-and-deployment.md`
- **Checklist triển khai & Review PR**:
  - [x] Ghi và đọc `materials/*/*/images/`, `lectures/*/visuals/`, `lectures/*/audio/` ở kho riêng tư; API trả URL ký có hạn
  - [x] Mở bài lâu hơn hạn của URL thì hình và lời đọc vẫn dùng được, không làm mất chữ chưa lưu
  - [x] URL ký đổi mỗi lần gọi: không làm giáo viên tải lại toàn bộ hình sau mỗi lần lưu, và không bị lưu vào `deck_json`
  - [x] Renderer, FFmpeg, PowerPoint, nhân bản bài và xóa bài đọc đúng kho mới
  - [x] Thêm bước chép file cũ sang bucket riêng tư vào danh sách việc khi triển khai (`spec/08`)
  - [x] Viết test: địa chỉ công khai của hình và lời đọc không mở được, URL ký mở được, hết hạn thì bị từ chối

---

### `[PR-PIPE-16]` Danh sách cách đọc của giáo viên, thay ngay trước khi đọc giọng
- **Labels**: `backend`, `P1`, `Size-L` (3h · ~300 dòng)
- **Blocked by**: `PR-AI-04`
- **Nhánh Git**: `feat/pr-pipe-16-pronunciations`
- **Giải thích bối cảnh & Lý do**:
  Hiện AI viết lời đọc theo kiểu phiên âm để máy đọc đúng, nên phụ đề cũng hiện phiên âm. Cần để lời đọc viết theo chính tả chuẩn, còn cách đọc là một danh sách riêng chỉ đưa cho máy đọc. Thiết kế ở [11, màn hình 3](11-user-flow.md).
- **File chạm tới**:
  - `apps/api/app/domains/pronunciations/` *(mới: bảng, API, thay chữ, tìm từ dễ đọc sai)* & `apps/api/app/domains/__init__.py`
  - `apps/api/alembic/versions/0013_pronunciations.py` *(mới)*
  - `apps/api/app/media/tts.py`, `apps/api/app/domains/lectures/narration.py`, `video_update.py` & `apps/api/app/workers/runs/video.py`
  - `apps/api/app/domains/lectures/composer.py` (prompt `write_narration`)
- **Checklist triển khai & Review PR**:
  - [x] Bảng cách đọc theo tài khoản, mỗi từ một dòng; dòng không có cách đọc nghĩa là giáo viên đã bấm **Đọc đúng rồi** (web chưa dùng, để sau). API xem, thêm, sửa, xóa, chỉ thấy danh sách của mình
  - [x] Thay trọn từ hoặc trọn cụm từ, ưu tiên cụm dài hơn; mục viết hoa toàn bộ chỉ khớp đúng chữ hoa
  - [x] Thay sau khi tách câu và ngay trước khi gọi TTS; `narration_script` và phụ đề giữ chữ chuẩn
  - [x] Dấu vết file giọng và `input_hash` tính từ chữ sau khi thay: đổi một từ chỉ đọc lại và tính phí các slide có từ đó
  - [x] Lần chạy `video` dùng danh sách chụp lúc bấm nút
  - [x] API trả các từ dễ đọc sai chưa kiểm tra của từng slide (chữ viết tắt, từ nước ngoài)
  - Bỏ bước thử giọng trên Colab (quyết định 2026-12-29): giáo viên tự nghe thử và chỉnh cách đọc
  - [x] Đổi prompt `write_narration` sang chính tả chuẩn, không phiên âm, không LaTeX. Làm chung với PR cách đọc của `PR-FE-19` để giáo viên có chỗ chỉnh cách đọc
  - [x] Viết test: phụ đề không đổi khi có cách đọc; bài không có từ đó không bị báo video cũ; không đọc được danh sách của người khác

---

### `[PR-PIPE-17]` Khoảng nghỉ sau mỗi cảnh và ẩn slide khỏi video
- **Labels**: `backend`, `design-system`, `P1`, `Size-M` (2h · ~180 dòng)
- **Blocked by**: `PR-AI-04`
- **Nhánh Git**: `feat/pr-pipe-17-scene-settings`
- **Giải thích bối cảnh & Lý do**:
  Trình sửa video cần hai chỉnh sửa đơn giản cho từng cảnh. Hiện khoảng nghỉ cố định 0,6 giây (`PAUSE_SEC`) và slide nào cũng vào video.
- **File chạm tới**:
  - `packages/design-system/src/types/slide.ts` & `apps/api/app/media/slide_spec.py`
  - `apps/api/app/workers/runs/video.py`
  - `apps/api/app/domains/lectures/video_update.py`, `pricing.py` & `lecture_view.py`
- **Checklist triển khai & Review PR**:
  - [x] Thêm hai trường tùy chọn cho slide ở cả TypeScript và Python: khoảng nghỉ (mặc định 0,6 giây, có giới hạn trên) và ẩn khỏi video. AI không điền hai trường này
  - [x] Slide ẩn không vào MP4, không vào mục lục, không bị đọc giọng; vẫn có khi trình chiếu và trong PowerPoint
  - [x] Slide ẩn thiếu lời đọc hoặc có lời đọc cũ không chặn dựng video; ẩn hết slide thì từ chối và nói rõ lý do
  - [x] Chỉ đổi khoảng nghỉ hoặc ẩn slide: video bị báo cũ, phí cập nhật 2 credit, không đọc lại giọng, lời đọc không bị báo cũ
  - [x] Viết test: bài cũ không có hai trường này cho video như trước và không bị báo cũ sau khi nâng cấp

---

## Track 3: Hoàn Thiện Giao Diện Web & Trình Sửa `SlideStudio` (19 Thẻ)

### `[PR-FE-01]` Tự động làm mới JWT (`refresh_token`) ngầm trên trình duyệt khi hết hạn 60 phút
- **Labels**: `frontend`, `P0`, `Size-M` (2h · ~140 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `feat/pr-fe-01-silent-jwt-refresh`
- **Giải thích bối cảnh & Lý do**:
  Backend trả về cả `access_token` (60 phút) và `refresh_token` (14 ngày), nhưng `apps/web/src/lib/api.ts` hiện chỉ lưu `access_token`. Giáo viên ngồi biên tập slide trên 60 phút rồi bấm *Lưu* sẽ bị văng lỗi `401` làm mất công sức gõ sửa trên màn hình.
- **File chạm tới**:
  - `apps/web/src/lib/api.ts`
  - `apps/web/src/app/page.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Lưu và xóa đồng bộ `refresh_token` trong `localStorage` khi đăng nhập / đăng xuất
  - [x] Trong `apiFetch`, khi gặp mã `401` (ngoại trừ các route `/auth/login`, `/auth/refresh`), tự gọi `POST /api/v1/auth/refresh` lấy token mới và gửi lại request ban đầu trong suốt với người dùng
  - [x] Áp dụng khóa `refreshPromise` dùng chung (Single-Flight) để nếu nhiều request gặp `401` cùng lúc thì chỉ gọi `/auth/refresh` đúng 1 lần duy nhất
  - [x] Chỉ khi máy chủ từ chối refresh token (`401`/`403`) mới xóa token và đưa người dùng về màn hình đăng nhập; mất mạng, `429`, `5xx` thì giữ phiên để thử lại. Tab khác đã đăng xuất hoặc đổi tài khoản thì không gửi request
  - [ ] Review PR: Thử làm hỏng `access_token` trong DevTools `localStorage` và bấm thao tác bất kỳ để xác nhận trang tự phục hồi mượt không nháy về màn Login

---

### `[PR-FE-02]` Tự nối lại luồng tiến độ SSE (`EventSource`) khi mạng Wi-Fi chập chờn
- **Labels**: `frontend`, `P1`, `Size-S` (1.5h · ~110 dòng)
- **Blocked by**: `PR-FE-01`
- **Nhánh Git**: `fix/pr-fe-02-sse-auto-reconnect`
- **Giải thích bối cảnh & Lý do**:
  *(Làm trên API hiện tại; khi chuyển sang luồng mới, `PR-FE-11` đổi sang ID bài giảng.)* Trong lúc chờ tạo video, nếu mạng chập chờn 1–2 giây làm ngắt `EventSource`, giao diện hiện tại dừng nhận tiến độ khiến giáo viên tưởng job bị treo.
- **File chạm tới**:
  - `apps/web/src/lib/api/events.ts`
  - `apps/web/src/features/lecture-workspace/use-lecture.ts`
  - `apps/web/src/features/job-progress/JobProgressPanel.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Khi `EventSource.onerror` xảy ra, đóng kết nối cũ và gọi `GET /api/v1/lectures/{lecture_id}` kiểm tra trạng thái thật của lần chạy; token hết hạn thì làm mới rồi mở lại, không làm mới được vì bị từ chối mới báo đăng nhập lại, `403` hoặc `404` thì báo không mở được bài và thôi thử
  - [x] Nếu lần chạy vẫn đang làm, hiển thị *"Mạng chập chờn, đang kết nối lại..."* và tự mở lại `EventSource` theo nhịp `2s → 4s → 8s → 8s` (tối đa 4 lần); hết lượt thì báo rõ và có nút *Thử lại*; có mạng trở lại (sự kiện `online`) thì nối ngay
  - [x] Đảm bảo dọn sạch cả `EventSource` lẫn `clearTimeout` trong hàm cleanup khi đổi bài giảng hoặc đóng component
  - [ ] Review PR: Bật chế độ *Offline* trong Chrome DevTools 3 giây lúc job đang chạy rồi bật *Online* lại → thanh tiến độ và dàn ý tiếp tục chạy đến `100%`

---

### `[PR-FE-03]` Tab *"Chọn từ Học liệu đã tải lên"* trong Form tạo bài giảng mới
- **Labels**: `frontend`, `P1`, `Size-M` (2h · ~160 dòng)
- **Blocked by**: `PR-FE-10`
- **Nhánh Git**: `feat/pr-fe-03-reuse-uploaded-materials`
- **Giải thích bối cảnh & Lý do**:
  Một cuốn giáo trình PDF tải lên 1 lần có thể dùng để tạo nhiều bài giảng khác nhau (bản tóm tắt ngắn, bản chi tiết, hoặc đổi môn học), nhưng `CreateLectureForm.tsx` hiện bắt người dùng chọn upload lại file từ máy tính mỗi lần tạo bài.
- **File chạm tới**:
  - `apps/web/src/lib/api.ts`
  - `apps/web/src/features/create-lecture/CreateLectureForm.tsx`
  - `apps/web/src/app/page.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Thêm công tắc chuyển chế độ ở đầu mục Học liệu: **`Tải file mới`** | **`Chọn tài liệu đã có`** (gọi `GET /api/v1/materials`)
  - [x] Hiển thị danh sách học liệu cũ gồm tên file, số trang, kích thước, nhãn `OCR` (nếu có) và trạng thái sẵn sàng (theo `indexing_status`)
  - [x] Chọn học liệu cũ vẫn chọn lại khoảng trang; trang đã đọc thì dùng ngay, không đọc lại
  - [x] Học liệu tải lên trước khi có `pages_read` (danh sách này rỗng dù học liệu đã có mục) được coi là đã đọc cả file: `POST /materials/{id}/pages` trả nguyên học liệu, không đọc lại nên không sinh mục trùng; `hasUnreadPages` ở web hiểu giống vậy
  - [x] Khi chọn học liệu cũ, bỏ qua bước gọi `POST /materials/upload` mà truyền thẳng `material_id` vào `POST /api/v1/lectures` để tạo bài nháp
  - [ ] Review PR: Kiểm tra giao diện trên cả nền Sáng và nền Tối, đảm bảo dùng các class token ngữ nghĩa (`bg-surface`, `text-fg`, `border-border`) (mới kiểm bằng cách đọc code, chưa xem bằng mắt)

---

### `[PR-FE-04]` Hiển thị công thức toán KaTeX trực tiếp trên khung xem trước `SlideStudio`
- **Labels**: `frontend`, `design-system`, `P1`, `Size-S` (1.5h · ~90 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `feat/pr-fe-04-web-katex-preview`
- **Giải thích bối cảnh & Lý do**:
  Video MP4 xuất từ `apps/renderer` đã vẽ công thức KaTeX đẹp, nhưng khung xem trước trên trình duyệt (`SlideStudio.tsx`) chưa truyền hàm `renderFormulaHtml` xuống `<ResponsiveSlideViewport />` nên giáo viên chỉ nhìn thấy mã LaTeX thô khi gõ sửa.
- **File chạm tới**:
  - `apps/web/package.json` & `pnpm-lock.yaml`
  - `apps/web/src/app/globals.css`
  - `apps/web/src/features/slide-studio/SlideStudio.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Cài đặt `katex` và `@types/katex` cho gói `@lecture/web`, nhúng `katex/dist/katex.min.css`
  - [x] Truyền callback `renderFormulaHtml` (dùng `katex.renderToString` với `displayMode: true, throwOnError: false`) vào `<ResponsiveSlideViewport />`
  - [x] Thêm dòng cảnh báo nhẹ dưới ô nhập LaTeX nếu phát hiện ngoặc `{...}` chưa đóng khít để giáo viên dễ phát hiện lỗi gõ
  - [ ] Review PR: Chạy `pnpm build:web` xanh và đính kèm ảnh chụp màn hình công thức phân số/tích phân hiển thị sắc nét trên khung 16:9

---

### `[PR-FE-05]` Tự động co cỡ chữ chống tràn khung 16:9 cho Tiêu đề dài, Danh sách dày & Hộp Code ✅
- **Labels**: `design-system`, `P1`, `Size-S` (1.5h · ~100 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `fix/pr-fe-05-slide-canvas-autofit`
- **Giải thích bối cảnh & Lý do**:
  Trong `<SlideCanvas />` (`packages/design-system/src/components/SlideCanvas.tsx`), khi gặp tiêu đề học thuật dài trên 85 ký tự hoặc đoạn code 16 dòng, chữ dễ bị đẩy xuống chạm vào dòng trích dẫn nguồn hoặc hộp phụ đề video.
- **File chạm tới**:
  - `packages/design-system/src/components/SlideCanvas.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Viết hàm tính thang cỡ chữ tất định theo độ dài chuỗi/số dòng cho Tiêu đề (`52px → 44px → 38px` kèm giới hạn 2 dòng)
  - [x] Tự động hạ cỡ chữ và khoảng cách dòng cho hộp `code_block` khi `> 10` dòng và cho danh sách `bullets` khi `>= 6` ý
  - [x] Chừa khoảng trống an toàn ở đáy khung (`bottom safe-zone`) khi `subtitleText` khác `null` để phụ đề không bao giờ đè lên chữ cuối cùng của slide
  - [x] Review PR: Mọi kích thước đều phải bọc qua hàm `px(...)` để khung `1920×1080` và `1280×720` khớp tỉ lệ tuyệt đối trên cả Web lẫn Remotion (cỡ chữ dùng `textPx`, không làm tròn)
- **Giới hạn đã biết**: tiêu đề cực dài (khoảng 160 ký tự) vẫn có thể xuống 3 dòng ở cỡ nhỏ nhất 38px.

---

### `[PR-FE-06]` Thanh công cụ Thêm, Nhân bản, Đổi vị trí và Xóa Slide trong `SlideStudio`
- **Labels**: `frontend`, `P1`, `Size-M` (2h · ~150 dòng)
- **Blocked by**: `PR-FE-12`
- **Nhánh Git**: `feat/pr-fe-06-slide-deck-crud-controls`
- **Giải thích bối cảnh & Lý do**:
  Giáo viên cần chủ động chèn thêm 1 slide bài tập về nhà, nhân bản 1 slide công thức để sửa nhanh, đảo thứ tự 2 trang hoặc xóa bớt trang không cần thiết trước khi xuất lại video.
- **File chạm tới**:
  - `apps/web/src/features/slide-studio/SlideStudio.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Thêm cụm nút thao tác cho trang đang chọn: `+ Thêm trang sau`, `Nhân bản` (khóa khi đạt trần `MAX_DECK_SLIDES`; slide còn cần kiểm tra thì phải bấm **Tôi đã kiểm tra** trước), `← Chuyển trái`, `Chuyển phải →`, `Xóa trang` (khóa nút Xóa khi chỉ còn 1 trang)
  - [x] Viết hàm chuẩn hóa đánh lại `slide_number` liên tục từ `1..N` sau mỗi thao tác còn `slide_id` giữ nguyên; slide thêm mới để trống `slide_id` cho máy chủ cấp và mang `grounding_status = "manual"`. Hình và âm thanh đi theo `slide_id`, web không gửi URL
  - [x] Cập nhật `selectedIdx` mượt mà theo trang vừa thêm/di chuyển/xóa
  - [ ] Review PR: Kiểm tra sau khi đảo chỗ và thêm trang mới, lưu slide gửi payload hợp lệ qua `PATCH /lectures/{id}/deck`

---

### `[PR-FE-07]` Nút tải `.pptx` và Khung thêm hình cho từng Slide trên `SlideStudio`
- **Labels**: `frontend`, `P1`, `Size-M` (2h · ~165 dòng)
- **Blocked by**: `PR-PIPE-07`, `PR-PIPE-08`
- **Nhánh Git**: `feat/pr-fe-07-studio-pptx-and-regen-image`
- **Giải thích bối cảnh & Lý do**:
  Đưa 2 tính năng xuất PowerPoint và thêm hình vào khung chờ ở Track 2 lên giao diện chỉnh sửa `SlideStudio` để giáo viên thao tác trực tiếp.
- **File chạm tới**:
  - `apps/web/src/lib/api.ts`
  - `apps/web/src/features/slide-studio/SlideStudio.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Thêm nút **Tải PowerPoint (.pptx)** trên thanh công cụ `SlideStudio` gọi `GET /lectures/{id}/export.pptx` tải file về máy (kèm chú thích rõ chữ sửa được còn công thức Toán và hình khoa học là ảnh PNG nên muốn sửa thì sửa trên web) và tự dọn `URL.revokeObjectURL`
  - [x] Thêm khu vực **Hình minh họa Slide** ở cột phải `SlideStudio`: hỗ trợ **Tạo bằng AI (2 credits)** (ghi rõ trước khi tạo là hình không chữ và sẽ được lưu vào kho hình chung của môn học), **Thêm hình của tôi** (riêng tư, 0 credit) và **Gỡ hình** (0 credit); cho sửa gợi ý trước khi tạo và chọn nhiều khung một lần
  - [x] Khi lần chạy `image` xong, cập nhật ngay vào slide đang mở trên khung 16:9 và đồng bộ lại số dư Credit trên `TopBar`
  - [ ] Review PR: Đảm bảo trong lúc đang chờ tạo hình, nút bấm hiện trạng thái loading và không cho bấm đúp trừ tiền 2 lần

---

### `[PR-FE-08]` Hộp thoại tra cứu Sổ cái sử dụng & Hoàn trả Credit (`CreditHistoryModal`)
- **Labels**: `frontend`, `P2`, `Size-S` (1.5h · ~150 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `feat/pr-fe-08-credit-history-modal`
- **Giải thích bối cảnh & Lý do**:
  Giúp người dùng minh bạch hoàn toàn về hạn mức: bấm vào số dư trên góc phải `TopBar` là xem được ngay lịch sử cộng/trừ từng bài giảng và các khoản hoàn tiền tự động từ `GET /api/v1/credits`.
- **File chạm tới**:
  - `packages/design-system/src/types/api.ts`
  - `apps/web/src/lib/api.ts`
  - `apps/web/src/features/credits/CreditHistoryModal.tsx` *(mới)*
  - `apps/web/src/features/top-bar/TopBar.tsx`
- **Checklist triển khai & Review PR**:
  - [ ] Khai báo kiểu `CreditTransactionItem` / `CreditOverview` trong `types/api.ts` và hàm `getCredits(token)` gọi `GET /api/v1/credits` trong `apps/web/src/lib/api.ts`
  - [ ] Biến huy hiệu Credit trên `TopBar` thành nút mở hộp thoại `CreditHistoryModal`, tự tải danh sách mới nhất mỗi khi mở
  - [ ] Hiển thị bảng rõ ràng: Thời gian, Nhãn loại giao dịch (màu xanh cho cộng/hoàn tiền, màu trung tính cho trừ phí), Nội dung, Số biến động (`+` / `-`) và Số dư sau đó
  - [ ] Hỗ trợ đóng bằng phím `Esc` và click ra ngoài hộp thoại
  - [ ] Review PR: Đính kèm ảnh chụp hộp thoại ở cả chế độ nền Sáng và nền Tối

---

### `[PR-FE-09]` Tách Component Danh sách lịch sử bài giảng có Tìm kiếm nhanh & Xóa bài cũ
- **Labels**: `frontend`, `P2`, `Size-S` (1.5h · ~140 dòng)
- **Blocked by**: `PR-PIPE-09`
- **Nhánh Git**: `feat/pr-fe-09-lecture-history-search-delete`
- **Giải thích bối cảnh & Lý do**:
  Khi số lượng bài giảng nhiều lên, cần tách phần danh sách bài cũ ra khỏi `page.tsx` thành component gọn gàng, hỗ trợ lọc nhanh theo tiêu đề/môn học và xóa bớt các bài nháp.
- **File chạm tới**:
  - `apps/web/src/features/lecture-history/LectureHistoryList.tsx` *(mới)*
  - `apps/web/src/lib/api.ts`
  - `apps/web/src/app/page.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Tách danh sách lịch sử bài giảng sang `LectureHistoryList.tsx` có ô lọc nhanh theo tên bài và môn học
  - [x] Thêm nút Xóa bài giảng (chỉ bật cho bài không có lần chạy đang hoạt động) có hộp xác nhận ngắn trước khi gọi `DELETE /api/v1/lectures/{id}`
  - [x] Nếu xóa đúng bài đang được mở xem, tự chuyển vùng hiển thị sang bài kế tiếp hoặc trạng thái mặc định an toàn
  - [ ] Review PR: Kiểm tra không còn lỗi TypeScript (`pnpm typecheck` xanh) và `page.tsx` ngắn gọn dễ đọc hơn

---

### `[PR-FE-10]` Màn hình Chuẩn bị: thông tin tiết dạy và khoảng trang
- **Labels**: `frontend`, `P0`, `Size-L` (2.5h · ~260 dòng)
- **Blocked by**: `PR-FLOW-03`, `PR-FLOW-10`, `PR-FE-01`
- **Nhánh Git**: `feat/pr-fe-10-prepare-step`
- **Giải thích bối cảnh & Lý do**:
  Form hiện tại hỏi số slide và chế độ xuất, rồi trừ tiền ngay. Bước 1 mới hỏi lớp, bài, số phút, trang cần dạy và chưa trừ credit.
- **File chạm tới**:
  - `apps/web/src/features/create-lecture/CreateLectureForm.tsx`
  - `apps/web/src/features/create-lecture/PageRangePicker.tsx` *(mới)*
  - `apps/web/src/lib/api.ts`
  - `packages/design-system/src/types/api.ts` & `tokens/slide-themes.ts`
- **Checklist triển khai & Review PR**:
  - [ ] Nhập lớp, tên bài, thời lượng, yêu cầu cần đạt và chọn trong 7 gói môn học; hỗ trợ chọn nhiều ảnh chụp trang sách gộp thành một học liệu; tự lưu bài nháp `draft` sớm lên máy chủ để đóng trang lúc chờ OCR vẫn còn nguyên; ở `PrepareStep` vẫn cho đổi học liệu và khoảng trang
  - [x] `PageRangePicker`: chọn trang đầu và trang cuối, hiện ảnh hai trang đó để xác nhận, báo ngay khi quá 30 trang
  - [x] Hiện phần tài liệu còn thiếu so với tiêu chuẩn môn, vẫn cho đi tiếp
  - [x] Lấy chi phí từ `/estimate`, xóa `estimateLectureCredits`; nút **Tạo nhanh** hiện hộp xác nhận chi phí **trước** khi chạy (hủy thì không chạy/chuyển trang); bấm **Tiếp tục đến dàn ý** tự bắt đầu đề xuất dàn ý ngay (kèm nút phụ *Tự viết dàn ý*)
  - [ ] Review PR: Tải lại trang giữa chừng thì bài nháp vẫn còn

---

### `[PR-FE-11]` Màn hình Duyệt dàn ý và tiến độ từng lần chạy
- **Labels**: `frontend`, `P0`, `Size-L` (2.5h · ~260 dòng)
- **Blocked by**: `PR-FE-10`, `PR-FE-02`, `PR-FLOW-04`, `PR-FLOW-11`
- **Nhánh Git**: `feat/pr-fe-11-outline-review`
- **Giải thích bối cảnh & Lý do**:
  Giáo viên cần sửa dàn ý trước khi trả tiền soạn slide, và cần biết hệ thống đang làm gì ở mọi lần chạy.
- **File chạm tới**:
  - `apps/web/src/features/outline-review/OutlineReview.tsx` *(mới)*
  - `apps/web/src/features/job-progress/JobProgressPanel.tsx`
  - `apps/web/src/app/page.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Sửa, thêm, xóa, đổi thứ tự các phần (kể cả tự viết dàn ý từ trống khi chưa chạy AI); cộng tổng số phút và cảnh báo khi lệch thời lượng tiết; hiện nhắc `outline_outdated` nếu thông tin Bước 1 vừa đổi
  - [x] Hiện trang nguồn của từng phần và yêu cầu cần đạt chưa có phần nào phụ trách
  - [x] Nút **Duyệt và soạn slide** ghi rõ số credit; nếu bài đã có slide thì cảnh báo slide sẽ được thay; nút **Đề xuất lại** hiện số lượt miễn phí ngày còn lại (hết lượt thì hỏi xác nhận `1 credit`)
  - [x] `JobProgressPanel` dùng chung cho mọi `kind`: tiến độ, thời gian dự kiến khi có đủ dữ liệu, nút **Dừng** (hộp xác nhận ghi điều kiện hoàn, dừng xong báo số credit đã hoàn)
  - [ ] Review PR: Đóng trang rồi mở lại lúc đang chạy thì thấy đúng tiến độ

---

### `[PR-FE-12]` `SlideStudio`: tự lưu, độ tin cậy và khôi phục bản trước
- **Labels**: `frontend`, `P0`, `Size-L` (2.5h · ~270 dòng)
- **Blocked by**: `PR-FLOW-05`, `PR-FE-11`
- **Nhánh Git**: `feat/pr-fe-12-studio-save-and-trust`
- **Giải thích bối cảnh & Lý do**:
  Nút lưu hiện tại kéo theo xuất lại toàn bộ. Giáo viên cũng chưa thấy ý nào cần kiểm tra, và không lấy lại được bản cũ.
- **File chạm tới**:
  - `apps/web/src/features/slide-studio/SlideStudio.tsx`
  - `apps/web/src/features/slide-studio/GroundingPanel.tsx` *(mới)*
  - `apps/web/src/lib/api.ts`
- **Checklist triển khai & Review PR**:
  - [x] Tự lưu sau khi ngừng gõ, gửi kèm `content_version`; gặp `409` thì mời tải bản mới và không làm mất chữ đang gõ; hiện cảnh báo `slides_outdated` nếu dàn ý Bước 2 đã đổi mà chưa soạn lại slide
  - [x] Hiện nhãn "Cần kiểm tra" kèm từng ý trong `grounding_issues`, đoạn gốc để đối chiếu và nút **Tôi đã kiểm tra** (slide `manual` do giáo viên tự thêm không hiện cảnh báo này)
  - [x] Nút **AI soạn lại slide này** ghi số credit; tách rõ nút **Khôi phục slide này** (khi slide có `previous_slide`) và **Khôi phục bộ slide trước** (khi bài có `deck_previous_json`)
  - [x] Khóa đúng phạm vi: chạy `outline`/`slides` mới khóa cả bài; chạy `slide_rewrite` hoặc `image` chỉ khóa đúng các slide đang xử lý, các slide khác và lúc dựng `video` vẫn sửa bình thường
  - [ ] Review PR: Mở hai tab cùng sửa thì không tab nào ghi đè âm thầm

---

### `[PR-FE-13]` Màn hình Trình chiếu có ghi chú cho giáo viên
- **Labels**: `frontend`, `design-system`, `P0`, `Size-M` (2h · ~200 dòng)
- **Blocked by**: `PR-FE-12`
- **Nhánh Git**: `feat/pr-fe-13-presenter-view`
- **Giải thích bối cảnh & Lý do**:
  Đứng lớp là mục đích chính của sản phẩm, nhưng web chưa có chế độ trình chiếu.
- **File chạm tới**:
  - `apps/web/src/app/present/[lectureId]/page.tsx` *(mới)*
  - `apps/web/src/features/presenter/PresenterView.tsx` *(mới)*
  - `packages/design-system/src/components/SlideCanvas.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Cửa sổ học sinh chỉ có slide toàn màn hình; cửa sổ giáo viên có ghi chú, slide kế tiếp và đồng hồ; hai cửa sổ đồng bộ qua `BroadcastChannel`
  - [x] Lớp học chỉ có một màn hình phản chiếu: chế độ một cửa sổ **không bao giờ** hiện ghi chú
  - [x] Điều khiển bằng phím mũi tên, phím cách và bút trình chiếu (Page Up, Page Down)
  - [x] Tải sẵn slide và hình khi mở, để mất mạng giữa giờ vẫn chiếu tiếp được
  - [x] Nhắc một lần nếu còn slide chưa kiểm tra; ẩn khung chờ hình
  - [ ] Review PR: Thử trên máy chiếu hoặc màn hình thứ hai thật

---

### `[PR-FE-14]` Màn hình Gửi học sinh: lời đọc, nghe thử và cập nhật video
- **Labels**: `frontend`, `P1`, `Size-L` (2.5h · ~280 dòng)
- **Blocked by**: `PR-FLOW-08`, `PR-FE-12`
- **Nhánh Git**: `feat/pr-fe-14-video-branch`
- **Giải thích bối cảnh & Lý do**:
  Nhánh video cần duyệt lời đọc trước khi trả tiền, và khi slide đổi thì chỉ làm lại phần bị ảnh hưởng.
- **File chạm tới**:
  - `apps/web/src/features/video-branch/NarrationReview.tsx` & `VideoPanel.tsx` *(mới)*
  - `apps/web/src/lib/api.ts`
- **Checklist triển khai & Review PR**:
  - [x] Sửa lời đọc từng slide, chọn giọng và tốc độ, nghe thử; hiện số lượt miễn phí ngày còn lại (vượt hạn mức ngày thì hỏi xác nhận `1 credit`)
  - [x] Slide có lời đọc cũ (do đổi chữ, đổi thông số `figure` hoặc đổi hình ở slide trọng tâm hình): ba lựa chọn *Cho AI viết lại*, *Tự sửa*, hoặc *Vẫn khớp*; liệt kê rõ số slide sửa tay đang chờ quyết định, còn slide chưa xử lý thì khóa nút dựng
  - [x] **Cập nhật video** hiện danh sách slide bị ảnh hưởng và phí lấy từ `/estimate`
  - [x] Xem và tải MP4; bật, sao chép và tắt link chia sẻ; hiện "Video đang là bản cũ" khi lệch slide
  - [ ] Review PR: Đổi thứ tự slide không yêu cầu duyệt lại lời đọc

---

### `[PR-FE-15]` Trang xem video cho học sinh
- **Labels**: `frontend`, `P1`, `Size-S` (1.5h · ~100 dòng)
- **Blocked by**: `PR-FLOW-08`
- **Nhánh Git**: `feat/pr-fe-15-student-share-page`
- **Giải thích bối cảnh & Lý do**:
  Học sinh mở link trên điện thoại, không có tài khoản và không phải nhập thông tin gì.
- **File chạm tới**:
  - `apps/web/src/app/s/[token]/page.tsx` *(mới)*
  - `apps/web/src/lib/api.ts`
- **Checklist triển khai & Review PR**:
  - [x] Hiện tên bài, trình phát video có chọn tốc độ phát (`0.75x`–`1.5x`) và mục lục thời gian (`chapters`) để chuyển nhanh tới từng phần/slide; không tải mã đăng nhập, không đặt cookie theo dõi
  - [x] Link đã tắt hiện "Link không còn hoạt động"
  - [x] URL video hết hạn khi đang xem thì tự xin lại và phát tiếp đúng chỗ
  - [x] Đặt `noindex` để link không lên công cụ tìm kiếm, và `Referrer-Policy: no-referrer` để không lộ token
  - [ ] Review PR: Thử trên Safari iOS và Chrome Android

---

### `[PR-FE-16]` Màn hình Chương trình của tôi ✅
- **Labels**: `frontend`, `P1`, `Size-L` (2.5h · ~250 dòng)
- **Blocked by**: `PR-FLOW-12`, `PR-FE-10`
- **Nhánh Git**: `feat/pr-fe-16-my-curricula`
- **Giải thích bối cảnh & Lý do**:
  Chương trình dạy do người dùng nạp, nên cần chỗ nạp, duyệt bảng AI tách ra và chọn bài khi soạn.
- **File chạm tới**:
  - `apps/web/src/features/curricula/CurriculumManager.tsx` & `CurriculumTable.tsx` *(mới)*
  - `apps/web/src/features/create-lecture/CreateLectureForm.tsx`
  - `apps/web/src/lib/api.ts`
- **Checklist triển khai & Review PR**:
  - [x] Nạp bằng file (`.xlsx`, `.docx`, `.pdf`, `.txt`, `.md`), dán chữ hoặc nhập tay; bảng sửa được chủ đề, tên bài, số tiết, trang nguồn và yêu cầu cần đạt
  - [x] Ô AI không tìm thấy hiện trống và được đánh dấu; phải bấm **Dùng chương trình này** thì mới chọn được khi tạo bài
  - [x] Bước Chuẩn bị có ô chọn chương trình và bài, chọn xong điền sẵn cả lớp, tên bài, thời lượng (từ số tiết), yêu cầu cần đạt và khoảng trang gợi ý; vẫn cho nhập tay hoàn toàn
  - [x] Hết lượt tách bảng miễn phí trong ngày thì hỏi xác nhận `1 credit` trước khi gửi file hoặc chữ dán (spec/11, mục 6). Số lượt còn lại và phí lấy từ `GET /curricula/quota`; web gửi `expected_cost` để không bị trừ ngoài ý muốn
  - [x] Review PR: Tách bảng lỗi thì vẫn nhập tay được trên cùng màn hình

---

### `[PR-FE-17]` Khung sửa thông số hình khoa học trong `SlideStudio`
- **Labels**: `frontend`, `P1`, `Size-M` (2h · ~190 dòng)
- **Blocked by**: `PR-PIPE-14`, `PR-FE-12`
- **Nhánh Git**: `feat/pr-fe-17-figure-editor`
- **Giải thích bối cảnh & Lý do**:
  Thông số do AI điền có thể sai. Giáo viên cần sửa được bằng ô nhập quen thuộc, không phải đọc JSON.
- **File chạm tới**:
  - `apps/web/src/features/slide-studio/FigureEditor.tsx` *(mới)*
  - `apps/web/src/features/slide-studio/SlideImageBox.tsx`
  - `apps/web/src/lib/api/`
- **Checklist triển khai & Review PR**:
  - [x] Nút **Sửa hình** chỉ hiện khi `image_source = "drawn"`; mỗi `kind` có ô nhập riêng, tên ô bằng tiếng Việt
  - [x] Vẽ lại sau khi ngừng gõ; lỗi hiện ngay tại ô sai và hình cũ còn nguyên
  - [x] Vẫn thay được bằng hình của giáo viên hoặc hình AI
  - [x] Ở gói môn có `figure_kinds`, nút **Tạo bằng AI** kèm lời nhắc hình có thể sai chi tiết
  - [ ] Review PR: Một người không biết lập trình tự đổi được góc nghiêng và trị số điện trở

---

### `[PR-FE-18]` Khung ba màn hình: Tài liệu, Slide, Video
- **Labels**: `frontend`, `testing`, `P1`, `Size-L` (3h · ~300 dòng)
- **Blocked by**: `PR-FE-12`, `PR-FE-14`
- **Nhánh Git**: `feat/pr-fe-18-three-screens`
- **Giải thích bối cảnh & Lý do**:
  Web đang chia bốn bước. Theo [11, mục 2](11-user-flow.md), mỗi bài giảng có ba màn hình, dàn ý được duyệt ngay trong màn hình Slide. Thẻ này sắp xếp lại phần đang có, chưa thêm tính năng cho video.
- **File chạm tới**:
  - `apps/web/src/app/(teacher)/(main)/lectures/[lectureId]/`
  - `apps/web/src/features/lecture-workspace/` (`LectureWorkspace.tsx`, `StepNav.tsx`, `PrepareStep.tsx`)
  - `apps/web/src/features/slide-studio/`
  - `apps/e2e/`
- **Checklist triển khai & Review PR**:
  - [x] Ba thẻ ở đầu trang, mỗi màn hình một địa chỉ; tải lại trang và nút Quay lại đúng chỗ; màn hình chưa mở được thì khóa và nói rõ còn thiếu gì
  - [x] Màn hình Tài liệu: hai cột, thanh dưới ghi chi phí, nút **Lập dàn ý** và **Tạo nhanh**
  - [x] Màn hình Slide: chưa có slide thì hiện dàn ý để duyệt; có slide rồi thì mở lại bằng nút **Xem dàn ý**
  - [x] Trình sửa slide ba cột: hình thu nhỏ bên trái (kéo đổi thứ tự, có cách làm bằng bàn phím), slide ở giữa, ô chỉnh theo phần đang chọn bên phải
  - [x] Màn hình Video tạm dùng lại `SendStep` hiện có
  - [x] Chuyển màn hình không làm mất chữ chưa lưu; màn hình hẹp thì cột phải thu thành ngăn kéo
  - [x] Sửa test trình duyệt theo luồng mới, chạy cả nền sáng và tối

---

### `[PR-FE-19]` Trình sửa video theo cảnh và chỉnh cách đọc
- **Labels**: `frontend`, `P1`, `Size-L` (4h · ~450 dòng, nên tách hai PR: chỉnh cảnh trước, cách đọc sau)
- **Blocked by**: `PR-FE-18`, `PR-PIPE-16`, `PR-PIPE-17`
- **Nhánh Git**: `feat/pr-fe-19-video-editor`
- **Giải thích bối cảnh & Lý do**:
  Giáo viên cần xem trước, sửa lời đọc và chỉnh cách đọc trước khi trả credit tạo video, mà không phải biết dựng phim.
- **File chạm tới**:
  - `apps/web/src/features/video-branch/` (`SendStep.tsx`, `SceneList.tsx`, `SceneNarration.tsx`, `SceneSettings.tsx`, `VideoOptions.tsx`)
  - `apps/web/src/lib/api/`
  - `packages/design-system/src/video/LectureComposition.tsx` *(dùng chung cho khung xem trước)*
  - `apps/e2e/`
- **Checklist triển khai & Review PR**:
  - [x] Danh sách cảnh bên trái có thời lượng và nhãn nhắc; khung xem trước và lời đọc ở giữa; phần chỉnh cảnh và chỉnh cả video bên phải
  - [x] Xem trước ngay trên trang bằng Remotion Player, không tốn credit, không tự gọi đọc giọng; cảnh chưa có giọng chạy không tiếng và ghi "Chưa có giọng đọc"
  - [x] Chọn một từ trong lời đọc, bấm **Cách đọc**, gõ cách đọc, **Nghe thử** (đọc câu chứa từ, chưa lưu cũng nghe được) rồi **Lưu**
  - [x] Chỉnh khoảng nghỉ, ẩn slide khỏi video, nút **Sửa slide này** mở đúng slide ở màn hình Slide
  - [x] Trang **Cách đọc của tôi**: xem, sửa, xóa
  - [x] Giữ đủ các việc của `PR-FE-14`: lời đọc cũ, phí cập nhật, tải MP4, link chia sẻ
  - [x] Thêm test trình duyệt: sửa cách đọc rồi tạo video, phụ đề xem trước vẫn là chữ chuẩn
  - Để sau (quyết định 2026-12-29): tô từ dễ đọc sai, nút **Đọc đúng rồi**, nhắc "Còn N từ chưa kiểm tra cách đọc"
  - [ ] Review PR: Một giáo viên chưa từng dựng phim tự sửa được một từ đọc sai và tạo video

---

## Track 4: Design System 3 Tầng Theo Môn Học (`SlideElement` & Motion) (9 Thẻ)

*(Thiết kế chi tiết xem tại [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md))*

### `[PR-DS-01]` Khai báo kiểu TypeScript `SlideElement` (Union 19 khối chuyên môn) & `BackgroundMotif` ✅
- **Labels**: `design-system`, `P1`, `Size-S` (1.5h · ~175 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `feat/pr-ds-01-ts-slide-element-types`
- **Giải thích bối cảnh & Lý do**:
  Bước mở đầu của Design System theo môn học: định nghĩa hợp đồng dữ liệu TypeScript chặt chẽ cho đủ **19 khối thành phần sư phạm** theo đúng mục 2 của `spec/04` (4 STEM + 4 CNTT + 4 Kinh tế–Xã hội + 4 Ngoại ngữ + 3 Chung: `objective_list`, `key_takeaways`, `mini_quiz`) dưới dạng Discriminated Union theo trường `type`, gắn tùy chọn vào `SlideSpec` và `SlideDeckSpec` để giữ tương thích ngược 100% với mọi bài giảng cũ.
- **File chạm tới**:
  - `packages/design-system/src/types/elements.ts` *(mới)*
  - `packages/design-system/src/types/slide.ts`
  - `packages/design-system/src/types/index.ts`
- **Checklist triển khai & Review PR**:
  - [x] Định nghĩa kiểu `BackgroundMotif = "none" | "blueprint_grid" | "terminal_dots" | "editorial_lines" | "clean_cards"`
  - [x] Định nghĩa đủ 19 interface thành phần ghép thành kiểu union `SlideElement` trong `types/elements.ts` kèm bảng hằng số `SLIDE_ELEMENT_META` (nhãn tiếng Việt, nhóm môn gợi ý)
  - [x] Thêm `elements?: SlideElement[]` và `visual_element_id?: string | null` vào `SlideSpec`; thêm `background_motif?: BackgroundMotif` vào `SlideDeckSpec` (để cả trình duyệt lẫn container độc lập `apps/renderer` đọc được trực tiếp từ JSON bài giảng); thêm `preferred_elements?: string[]`, `visual_style_prompt?: string`, `background_motif?: BackgroundMotif` vào `SubjectPackDraft` và `SubjectPackInfo`
  - [x] Review PR: Chạy `pnpm typecheck` trên toàn monorepo xanh tuyệt đối mà không phải sửa bất kỳ bài giảng cũ nào

---

### `[PR-DS-02]` Đồng bộ Pydantic Schema `SlideElement` & Migration mở rộng bảng `subject_packs` ✅
- **Labels**: `backend`, `design-system`, `P1`, `Size-M` (2h · ~195 dòng)
- **Blocked by**: `PR-DS-01`, `PR-CORE-01`
- **Nhánh Git**: `feat/pr-ds-02-python-element-schema-and-packs`
- **Giải thích bối cảnh & Lý do**:
  Backend Python (`apps/api`) cần hiểu đúng cấu trúc 19 khối `SlideElement` vừa khai báo bên TypeScript để validate dữ liệu từ LLM, đồng thời lưu cấu hình `preferred_elements`, `visual_style_prompt` và `background_motif` cho cả 7 gói môn học dựng sẵn lẫn các gói môn học tùy chỉnh trong PostgreSQL.
- **File chạm tới**:
  - `apps/api/app/media/slide_spec.py`
  - `apps/api/app/domains/lectures/models.py` & `schemas.py` & `packs.py` & `composer.py`
  - `apps/api/alembic/versions/0008_subject_pack_design_preset.py` *(mới)*
  - `apps/api/tests/test_subject_packs.py`
- **Checklist triển khai & Review PR**:
  - [x] Khai báo đủ 19 model Pydantic ghép thành Discriminated Union `SlideElement = Annotated[Union[...], Field(discriminator="type")]` trong `app/media/slide_spec.py`; gắn `elements: list[SlideElement] = Field(default_factory=list)` vào `SlideSpec` và `background_motif: str = "none"` vào `SlideDeckSpec` (do `LectureComposer` tự gán từ `pack.background_motif`); tên trường và quy ước công thức `$...$` giống hệt `types/elements.ts` (`spec/04` mục 2)
  - [x] Tạo migration thêm 3 cột `preferred_elements` (`JSONB`, default `[]`), `visual_style_prompt` (`Text`, default `""`) và `background_motif` (`String(32)`, default `"none"`) vào bảng `subject_packs`
  - [x] Điền cấu hình chuẩn của 3 trường này cho cả 7 gói mặc định trong `BUILTIN_SUBJECT_PACKS` (`packs.py`)
  - [x] Review PR: Kiểm tra cả bài giảng JSON cũ (không có khóa `elements` / `background_motif`) lẫn JSON mới đều parse qua `SlideDeckSpec.model_validate` thành công

---

### `[PR-DS-03]` Lớp vẽ Họa tiết nền mờ theo môn (`SlideBackdropMotif`) trên `<SlideCanvas />`
- **Labels**: `design-system`, `P1`, `Size-S` (1.5h · ~110 dòng)
- **Blocked by**: `PR-DS-01`
- **Nhánh Git**: `feat/pr-ds-03-slide-backdrop-motifs`
- **Giải thích bối cảnh & Lý do**:
  Giúp người xem nhận ra ngay "chất" của từng môn học ngay từ ánh nhìn đầu tiên (lưới tọa độ kỹ thuật mờ cho Toán–Lý, chấm bi terminal cho CNTT, đường kẻ tạp chí học thuật cho Kinh tế–Xã hội) mà vẫn đảm bảo độ tương phản chữ cao trên cả nền Sáng và nền Tối.
- **File chạm tới**:
  - `packages/design-system/src/components/SlideBackdropMotif.tsx` *(mới)*
  - `packages/design-system/src/components/SlideCanvas.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Tạo component `<SlideBackdropMotif motif={...} theme={...} scale={...} />` vẽ họa tiết bằng SVG/CSS thuần nhẹ với độ mờ rất tinh tế (`opacity: 0.05..0.09` dựa trên `theme.is_dark`)
  - [x] Mở rộng `SlideCanvasProps["deck"]` nhận thêm `"background_motif"` và đặt lớp `<SlideBackdropMotif motif={deck.background_motif ?? "none"} ... />` nằm ngay dưới lớp nội dung (`pointerEvents: "none"`) trong `<SlideCanvas />`
  - [x] Thêm `background_motif` vào `video_input_hash` (chỉ khi khác `"none"`, để video cũ không bị báo là đã cũ)
  - [ ] Review PR: Đính kèm ảnh chụp 4 họa tiết trên cả nền `stem_blueprint` (Tối) và `modern_light` (Sáng), đảm bảo họa tiết không làm rối mắt hay giảm độ rõ của chữ nhỏ

---

### `[PR-DS-04]` Bộ Component `SlideElement` cho nhóm Toán – Lý – Hóa – Kỹ thuật (`stem_math_physics`)
- **Labels**: `design-system`, `P1`, `Size-M` (2h · ~210 dòng)
- **Blocked by**: `PR-DS-01`, `PR-FE-04`
- **Nhánh Git**: `feat/pr-ds-04-stem-elements`
- **Giải thích bối cảnh & Lý do**:
  Hiện thực 4 khối sư phạm cốt lõi nhất của môn khoa học tự nhiên để trình bày định lý, giải nghĩa đại lượng kèm đơn vị SI, biến đổi từng bước và cảnh báo lỗi sai dấu/điều kiện.
- **File chạm tới**:
  - `packages/design-system/src/components/elements/StemElements.tsx` *(mới)*
  - `packages/design-system/src/components/elements/ElementRenderer.tsx` *(mới)*
  - `packages/design-system/src/components/SlideCanvas.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Hiện thực `TheoremBox` (nhãn phân loại *Định lý / Hệ quả*, tách *Giả thiết* & *Kết luận*)
  - [x] Hiện thực `FormulaLegend` (khung công thức KaTeX ở trên + lưới thẻ giải thích ký hiệu `items[].symbol` & đơn vị chữ thường, hiện là `[N]`, `[kg]`, ở dưới)
  - [x] Hiện thực `StepDerivation` (chuỗi `Bước 1 → Bước 2 → Bước 3` kèm ghi chú phép biến đổi) và `PitfallAlert` (hộp cảnh báo lỗi thường mắc)
  - [x] Một hàm dùng chung vẽ câu chữ xen công thức `$...$` (`\$` là dấu đô la thật) cho các trường ghi trong `spec/04` mục 2; DS-07 dùng lại
  - [x] Tạo `ElementRenderer.tsx` điều phối theo `element.type` và tích hợp vào `<SlideCanvas />`
  - [x] Thêm `elements` vào `video_input_hash` và `visible_text` (chỉ khi có khối, để video và lời đọc cũ không bị báo là đã cũ)
  - [ ] Review PR: Mọi cỡ chữ, bo góc, padding đều nhân qua hàm `px(...)` và hiển thị đẹp ở cả `1080p` lẫn `720p`

---

### `[PR-DS-05]` Bộ Component `SlideElement` cho nhóm CNTT & Lập trình (`computer_science`)
- **Labels**: `design-system`, `P1`, `Size-M` (2h · ~220 dòng)
- **Blocked by**: `PR-DS-04`
- **Nhánh Git**: `feat/pr-ds-05-cs-elements`
- **Giải thích bối cảnh & Lý do**:
  Dạy lập trình và kiến trúc phần mềm cần làm nổi bật đúng dòng code đang giảng, thấy rõ dữ liệu Input → Output và vẽ sơ đồ luồng hệ thống bằng SVG sắc nét (thay vì dùng ảnh AI hay viết sai tên hàm/giao thức).
- **File chạm tới**:
  - `packages/design-system/src/components/elements/CsElements.tsx` *(mới)*
  - `packages/design-system/src/components/elements/ElementRenderer.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Hiện thực `CodeSpotlight` (thanh tiêu đề cửa sổ kiểu IDE + badge ngôn ngữ + cột số dòng + làm sáng các dòng trong `highlight_lines`, làm mờ nhẹ các dòng còn lại)
  - [x] Hiện thực `IoTrace` (2 khung song song `Input` → `Output` font monospace)
  - [x] Hiện thực `FlowDiagram` (vẽ 3–5 nút kiến trúc nối mũi tên SVG có nhãn trên cạnh, tự căn đều ngang/dọc)
  - [x] Hiện thực `ComplexityChips` (huy hiệu `Time: O(...)`, `Space: O(...)` kèm thẻ *Ưu điểm vs Đánh đổi*)
  - [ ] Review PR: Thử với đoạn code Python 14 dòng và sơ đồ 5 bước có chữ tiếng Việt dài xem có bị cắt chữ ở nút cuối không

---

### `[PR-DS-06]` Bộ Component `SlideElement` cho nhóm Kinh tế – Xã hội – Pháp luật – Quản trị (`humanities_business`)
- **Labels**: `design-system`, `P1`, `Size-M` (1.5h · ~180 dòng)
- **Blocked by**: `PR-DS-04`
- **Nhánh Git**: `feat/pr-ds-06-humanities-elements`
- **Giải thích bối cảnh & Lý do**:
  Các môn Kinh tế, Lịch sử, Luật và Quản trị cần làm nổi bật con số thống kê, tiến trình lịch sử theo mốc thời gian, quan hệ nguyên nhân – hệ quả và hộp trích dẫn điều khoản/văn bản gốc trang trọng.
- **File chạm tới**:
  - `packages/design-system/src/components/elements/HumanitiesElements.tsx` *(mới)*
  - `packages/design-system/src/components/elements/ElementRenderer.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Hiện thực `StatCards` (lưới 2–3 thẻ con số lớn nổi bật kèm mô tả ngắn và nguồn trích dẫn)
  - [x] Hiện thực `TimelineStrip` (trục thời gian ngang cho 3–5 mốc giai đoạn/sự kiện)
  - [x] Hiện thực `CauseEffectMatrix` (2 cột đối xứng có mũi tên nhân quả ở giữa) và `SourceQuote` (khung trích dẫn nguyên văn có dấu ngoặc kép lớn & mã `sec_XX`)
  - [ ] Review PR: Kiểm tra độ tương phản chữ đặc biệt trên hai bảng màu sáng `modern_light` và `minimal_slate` (mặc định của nhóm môn này)

---

### `[PR-DS-07]` Bộ Component `SlideElement` cho nhóm Ngoại ngữ (`languages`) & Sư phạm chung (`general`)
- **Labels**: `design-system`, `P1`, `Size-M` (2h · ~235 dòng)
- **Blocked by**: `PR-DS-04`
- **Nhánh Git**: `feat/pr-ds-07-language-and-general-elements`
- **Giải thích bối cảnh & Lý do**:
  Hoàn thiện nốt 4 khối dạy từ vựng/ngữ pháp/hội thoại cho môn Ngoại ngữ cùng 3 khối sư phạm nền tảng (`ObjectiveList`, `KeyTakeaways`, `MiniQuiz`) dùng chung cho mọi môn học và `CustomSubjectPack` theo đúng mục 2.4–2.5 của `spec/04`.
- **File chạm tới**:
  - `packages/design-system/src/components/elements/LanguageAndGeneralElements.tsx` *(mới)*
  - `packages/design-system/src/components/elements/ElementRenderer.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Hiện thực `VocabCard` (từ vựng + từ loại + phiên âm `/IPA/` + nghĩa + câu ví dụ) và `GrammarPattern` (các viên thuốc màu ghép thành công thức câu `[S] + [V] + ...`)
  - [x] Hiện thực `DialogueBubbles` (bong bóng hội thoại 2 vai A/B căn trái/phải) và `ErrorCorrectionPair` (câu Sai gạch đỏ ✗ đặt cạnh câu Đúng tô xanh ✓)
  - [x] Hiện thực 3 khối dùng chung: `ObjectiveList` (mục tiêu đầu bài gắn nhãn bậc Bloom), `KeyTakeaways` (thẻ tóm tắt ghi nhớ cuối chương có dấu tích `✓`) và `MiniQuiz` (câu hỏi trắc nghiệm 3–4 đáp án A/B/C/D tô sáng đáp án đúng khi `revealAnswer = true`); câu chữ của 3 khối này vẽ công thức `$...$` bằng hàm chung của DS-04
  - [ ] Review PR: Kiểm tra font chữ hiển thị đầy đủ các ký tự phiên âm quốc tế IPA (`/ˈʃedjuːl/`, `/θ/`, `/ð/`) và đủ 19 case trong `ElementRenderer.tsx`

---

### `[PR-DS-08]` Hiệu ứng chuyển động theo Frame trên Remotion cho các `SlideElement`
- **Labels**: `design-system`, `P2`, `Size-M` (2h · ~150 dòng)
- **Blocked by**: `PR-DS-05`, `PR-DS-06`, `PR-DS-07`
- **Nhánh Git**: `feat/pr-ds-08-remotion-element-motion`
- **Giải thích bối cảnh & Lý do**:
  Trên Video MP4, thay vì cả trang bài giải Toán hay đoạn hội thoại bung ra tĩnh ngay từ giây thứ 0, các phần tử con trong `SlideElement` nên xuất hiện nhịp nhàng theo tiến trình thời gian của slide để giữ sự tập trung của người học.
- **File chạm tới**:
  - `packages/design-system/src/components/SlideCanvas.tsx` (mở rộng `SlideMotionState`)
  - `packages/design-system/src/components/elements/*`
  - `packages/design-system/src/video/LectureComposition.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Mở rộng `SlideMotionState` thêm `progressRatio` (`0..1`) và `getStepProgress(stepIndex, totalSteps)` (mặc định bằng `1` trên trình duyệt Web để lúc gõ sửa luôn thấy đầy đủ mọi phần tử!)
  - [x] Bên `LectureComposition.tsx` (chế độ `animation_style === "smooth"`): cho từng bước của `StepDerivation`, từng mốc của `TimelineStrip` và từng lượt thoại của `DialogueBubbles` hiện tuần tự theo thời lượng slide
  - [x] Với `MiniQuiz`: giữ ẩn đáp án đúng trong 70% thời lượng đầu của slide và tự bật `revealAnswer = true` ở 30% thời lượng cuối khi thầy/cô chốt đáp án
  - [ ] Review PR: Đảm bảo khi giáo viên chọn `animation_style === "none"`, mọi phần tử hiển thị tức thì 100% không có hiệu ứng thừa

---

### `[PR-DS-09]` Hướng dẫn LLM sinh `SlideElement` theo môn & Khung sửa nhanh trong `SlideStudio`
- **Labels**: `backend`, `frontend`, `P1`, `Size-L` (2.5h · ~230 dòng)
- **Blocked by**: `PR-DS-02`, `PR-DS-07`
- **Nhánh Git**: `feat/pr-ds-09-composer-and-studio-elements`
- **Giải thích bối cảnh & Lý do**:
  Khép kín vòng lặp từ AI đến tay giáo viên: cập nhật prompt của `LectureComposer` và `PackAssistantService` để AI biết chọn đúng `preferred_elements` của từng môn khi soạn bài, đồng thời cho phép giáo viên sửa nội dung các khối element đó ngay trên `SlideStudio` (và hỗ trợ hiển thị fallback trên bản HTML5/PNG của Python).
- **File chạm tới**:
  - `apps/api/app/domains/lectures/composer.py` & `pack_assistant.py`
  - `apps/api/app/media/slide_renderer.py`
  - `apps/web/src/features/slide-studio/SlideStudio.tsx`
- **Checklist triển khai & Review PR**:
  - [x] Đưa danh sách `pack.preferred_elements` kèm ví dụ JSON ngắn gọn và quy ước công thức (`spec/04` mục 2) vào prompt soạn chương của `LectureComposer` (và cập nhật Mock Mode sinh thử ít nhất 1 `SlideElement` mẫu đúng môn học để dễ test local)
  - [x] Thêm `elements` vào `SlideDraft` với cùng bộ lọc `keep_valid_elements` (một khối sai chỉ mất khối đó); mã `source_section_id` AI bịa thì bỏ; `bloom_level` lạ ở một mục tiêu thì bỏ riêng nhãn đó
  - [x] Ô bắt buộc của khối để trống khi giáo viên sửa: chỉ rõ ô nào, không để cả lần lưu bị `422` với câu lỗi chung
  - [x] Cập nhật `PackAssistantService` để khi giáo viên tạo môn mới, LLM tự chọn luôn `preferred_elements`, `background_motif` và `visual_style_prompt` phù hợp
  - [x] Trong `SlideStudio.tsx`, hiển thị khung chỉnh sửa các trường văn bản của `activeSlide.elements` (và nút xóa/thêm nhanh element mẫu)
  - [x] Bổ sung khối render HTML/text tương ứng trong `slide_renderer.py` để bản trình chiếu HTML5 độc lập cũng hiển thị đầy đủ dữ liệu trong `elements`, kể cả công thức `$...$`
  - [x] File PowerPoint (`pptx_exporter.py`) có đủ nội dung của `elements`; bước kiểm tra tiêu chuẩn đầu ra (`standards_check.py`) nhận công thức và code nằm trong khối
  - [ ] Review PR: Tạo thử 1 bài môn Toán và 1 bài môn Ngoại ngữ ở chế độ Mock, kiểm tra cả Web Studio, HTML5, PowerPoint lẫn MP4 đều lên đúng khối chuyên môn

---

## Track 5: Kho Visual Element AI Tách Nền & Tái Sử Dụng (`pgvector`) (7 Thẻ)

*(Thiết kế chi tiết xem tại Mục 3–5 của [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md))*

### `[PR-LIB-01]` Tách nền PNG trong suốt (`RGBA`) trên Runpod `image_worker` & Mock Mode
- **Labels**: `ai-runpod`, `backend`, `P1`, `Size-M` (2h · ~140 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `feat/pr-lib-01-transparent-png-sticker-gen`
- **Giải thích bối cảnh & Lý do**:
  Hình minh họa loại `sticker`, `character` cần được tách nền thành **PNG kênh Alpha trong suốt (`RGBA`)** ngay trên GPU để khi đặt lên slide nền Tối hay đổi sang slide nền Sáng đều tiệp màu tự nhiên, không bị dính khung nền chữ nhật lạc tông.
- **File chạm tới**:
  - `infra/runpod/image_worker/Dockerfile` & `handler.py`
  - `apps/api/app/media/image_gen.py`
  - `apps/api/tests/test_transparent_placeholder.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [ ] Trong `infra/runpod/image_worker/handler.py`, nạp sẵn bộ tách nền nhẹ (`rembg` / `BiRefNet-lite`) một lần lúc khởi động worker; khi input có `transparent_bg: true`, xóa phông và trả về PNG `RGBA` (đã dùng `BiRefNet-lite` và chạy thử bằng CPU khi build image; **chưa chạy trên GPU thật**)
    - Khi thử trên GPU thật: xem viền sticker trên nền tối. Nếu còn quầng màu nền cũ thì cân nhắc bước `refine_foreground` như [`handler.py` của tác giả BiRefNet](https://huggingface.co/ZhengPeng7/BiRefNet/blob/main/handler.py).
  - [x] Mở rộng `ImageGenService.generate_image(..., transparent_bg: bool = False)` truyền cờ này sang Runpod worker
  - [x] Cập nhật `ImageGenService._draw_placeholder`: khi `transparent_bg=True`, vẽ sticker hình học mẫu trên nền `RGBA` trong suốt (`(0, 0, 0, 0)`) để lập trình viên test giao diện Sáng/Tối ở máy local không cần GPU!
  - [x] Review PR: Viết unit test kiểm tra ảnh trả về từ Mock Mode khi `transparent_bg=True` có `Image.open(...).mode == "RGBA"` và góc ảnh có `alpha == 0`

---

### `[PR-LIB-02]` Bảng `visual_elements` (`pgvector` HNSW) & Trang kiểm duyệt trên SQLAdmin (`/admin`)
- **Labels**: `backend`, `P1`, `Size-M` (2h · ~180 dòng)
- **Blocked by**: `PR-CORE-01`
- **Nhánh Git**: `feat/pr-lib-02-visual-elements-model-and-admin`
- **Giải thích bối cảnh & Lý do**:
  Tạo kho lưu trữ trong PostgreSQL cho toàn bộ các Visual Element hình ảnh đã sinh ra, đi kèm chỉ mục vector `HNSW` để tra cứu ngữ nghĩa tốc độ cao và tích hợp ngay vào giao diện `/admin` để Admin duyệt hình chuẩn (`verified`) hoặc ẩn hình lỗi (`hidden`).
- **File chạm tới**:
  - `apps/api/app/domains/elements/__init__.py` & `models.py` & `schemas.py` *(mới)*
  - `apps/api/app/domains/__init__.py`
  - `apps/api/app/admin/views.py`
  - `apps/api/alembic/versions/0011_create_visual_elements_table.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Tạo model `VisualElement` (`visual_elements`) với đầy đủ các cột theo `spec/04`: `subject_pack`, `kind` (`sticker`|`character`|`scene`|`motif`), `concept_key`, `title`, `tags`, `prompt_used`, `storage_key`, `width`, `height`, `has_alpha`, `embedding Vector(1024)`, `usage_count`, `status` (`auto`|`verified`|`hidden`), `is_public`, `created_by_id`
  - [x] Gắn chỉ mục `HNSW` (`vector_cosine_ops`) trên cột `embedding` và chỉ mục B-Tree trên `(subject_pack, status)`
  - [x] Đăng ký `VisualElementAdmin` vào `app/admin/views.py` hiển thị ảnh thu nhỏ, số lượt tái sử dụng `usage_count`, bộ lọc theo `subject_pack` và trạng thái `status`
  - [ ] Review PR: Chạy `alembic upgrade head` & `downgrade -1` mượt và mở `/admin` thấy mục quản lý `Visual Elements` hoạt động

---

### `[PR-LIB-03]` Dịch vụ `ElementLibraryService`: Tìm bằng `pgvector`, tạo bằng FLUX khi được yêu cầu
- **Labels**: `backend`, `P1`, `Size-M` (2h · ~190 dòng)
- **Blocked by**: `PR-LIB-01`, `PR-LIB-02`, `PR-DS-02`
- **Nhánh Git**: `feat/pr-lib-03-element-lookup-or-generate-service`
- **Giải thích bối cảnh & Lý do**:
  Trái tim của cơ chế tiết kiệm chi phí GPU tích lũy: mỗi khi cần hình minh họa cho một khái niệm thuộc môn học, tìm trong kho `visual_elements` trước; nếu đạt độ tương đồng ngữ nghĩa `>= 0.86` thì dùng lại ngay. Khi giáo viên bấm tạo hình mới, ghép `visual_style_prompt`, gọi FLUX và cất vào kho.
- **File chạm tới**:
  - `apps/api/app/domains/elements/service.py` *(mới)*
  - `apps/api/app/core/config.py` (thêm `ELEMENT_REUSE_SIMILARITY_THRESHOLD: float = 0.86`)
- **Checklist triển khai & Review PR**:
  - [x] Viết hàm `find_matching_element(db, concept_text, subject_pack, kind)`: tìm bằng `pgvector` cosine similarity (nếu bật `EMBEDDING_ENABLED=true`, ưu tiên bản ghi `verified` và cùng `subject_pack` hoặc `'shared'`) + fallback khớp chuẩn hóa `concept_key` khi chạy local tắt embedding
  - [x] Khi tìm thấy: tăng `usage_count += 1` và trả ngay hình trên R2/MinIO; hàm tìm **không bao giờ** gọi model vẽ hình
  - [x] Viết hàm `create_visual_element(...)` chỉ dùng trong lần chạy `image`: ghép `concept_prompt + pack.visual_style_prompt + "isolated subject, no text, no labels, no watermark"`, gọi `ImageGenService` (`transparent_bg=True` cho `sticker`/`character`), lưu lên `elements/{subject_pack}/{uuid}.png` và ghi vào `visual_elements`
  - [ ] Review PR: Đảm bảo các bản ghi có `status == "hidden"` bị loại bỏ hoàn toàn khỏi mọi câu truy vấn tìm kiếm

---

### `[PR-LIB-04]` Tích hợp Kho Element vào lần chạy `slides` và `image`
- **Labels**: `backend`, `P1`, `Size-M` (1.5h · ~130 dòng)
- **Blocked by**: `PR-LIB-03`
- **Nhánh Git**: `feat/pr-lib-04-worker-element-reuse-flywheel`
- **Giải thích bối cảnh & Lý do**:
  Nối `ElementLibraryService` vào worker để slide dùng lại hình có sẵn miễn phí. Kho không có hình thì để khung chờ, không tự gọi model sinh ảnh.
- **File chạm tới**:
  - `apps/api/app/workers/lecture_jobs.py`
- **Checklist triển khai & Review PR**:
  - [x] Lần chạy `slides` chỉ gọi `find_matching_element(...)` cho slide chưa có hình từ tài liệu, lưu `slide.visual_element_id`; không thấy thì để khung chờ
  - [x] Lần chạy `image` tạo hình mới theo yêu cầu của giáo viên và lưu vào kho
  - [x] Giữ nền trong suốt khi vẽ slide ra PNG: `media/slide_renderer.py` (dòng 465) đang `.convert("RGB")` làm mất nền trong suốt; cần dán ảnh kèm mask alpha
  - [x] Ghi nhận vào `agent_trace` và dòng tiến độ SSE số hình lấy từ kho và số khung chờ (ví dụ: *"Đã dùng 2 hình có sẵn, 1 chỗ chờ thêm hình"*)
  - [ ] Review PR: Kiểm tra khi chạy song song `MAX_MEDIA_CONCURRENCY = 3` không bị lỗi xung đột session SQLAlchemy (mỗi lượt ghi kho mở session ngắn độc lập hoặc ghi tuần tự sau khi nhận ảnh)

---

### `[PR-LIB-05]` Nhóm REST API `/api/v1/elements` (Tra cứu kho & Admin duyệt)
- **Labels**: `backend`, `P1`, `Size-M` (1.5h · ~150 dòng)
- **Blocked by**: `PR-LIB-03`
- **Nhánh Git**: `feat/pr-lib-05-elements-rest-endpoints`
- **Giải thích bối cảnh & Lý do**:
  Cung cấp các endpoint theo đúng đặc tả tại [06-api-and-realtime-events.md](06-api-and-realtime-events.md) để giao diện Web `SlideStudio` có thể duyệt tìm kho hình theo môn học. Tạo hình mới vẫn đi qua `POST /lectures/{id}/images` (`PR-PIPE-08`), không mở đường trừ credit thứ hai.
- **File chạm tới**:
  - `apps/api/app/domains/elements/router.py` *(mới)*
  - `apps/api/app/main.py` (gắn router `/api/v1/elements`)
  - `apps/api/app/domains/lectures/router.py` (hỗ trợ gắn miễn phí `visual_element_id` vào 1 slide)
- **Checklist triển khai & Review PR**:
  - [x] Mở `GET /api/v1/elements?subject_pack=...&kind=...&q=...` trả danh sách element công khai (`status != 'hidden'`), sắp xếp theo độ khớp từ khóa/ngữ nghĩa, ưu tiên `verified` và `usage_count` cao
  - [x] Không trả `prompt_used` và người tạo ra ngoài, vì gợi ý của giáo viên có thể chứa thông tin riêng
  - [x] Mở `PATCH /api/v1/admin/elements/{element_id}` (chỉ Admin) để đổi nhanh `status` (`verified` / `hidden`), `title` và `tags`
  - [x] Hỗ trợ chọn gắn một `visual_element_id` có sẵn vào slide bất kỳ với chi phí **0 credit**
  - [ ] Review PR: Kiểm tra phân trang (`limit <= 50`, `offset`) trên `GET /api/v1/elements` để phản hồi luôn nhẹ

---

### `[PR-LIB-06]` Hộp thoại *"Thư viện Visual Element của môn"* (`ElementLibraryModal`) trong `SlideStudio`
- **Labels**: `frontend`, `P1`, `Size-M` (2h · ~195 dòng)
- **Blocked by**: `PR-LIB-05`, `PR-FE-07`
- **Nhánh Git**: `feat/pr-lib-06-studio-element-library-modal`
- **Giải thích bối cảnh & Lý do**:
  Trải nghiệm trực quan cho giáo viên khi biên tập slide: bấm một nút là mở được kho Sticker/Minh họa tách nền sẵn của đúng môn đang dạy để chọn thay miễn phí tức thì, hoặc bấm vẽ mới bổ sung vào kho khi chưa có hình ưng ý.
- **File chạm tới**:
  - `apps/web/src/features/slide-studio/ElementLibraryModal.tsx` *(mới)*
  - `apps/web/src/features/slide-studio/SlideStudio.tsx`
  - `apps/web/src/lib/api.ts`
- **Checklist triển khai & Review PR**:
  - [x] Tạo `ElementLibraryModal.tsx` có thanh tìm kiếm `q`, bộ lọc theo môn học (mặc định chọn sẵn môn của bài giảng hiện tại + kho dùng chung) và lọc theo loại (`Sticker tách nền`, `Nhân vật`, `Cảnh minh họa`)
  - [x] Hiển thị lưới ảnh trên nền caro mờ để giáo viên nhận biết rõ các ảnh PNG đã tách nền trong suốt, kèm huy hiệu `✓ Đã duyệt` cho hình `verified` và nhãn `Miễn phí (0 credit)`
  - [x] Thêm tab/khung nhỏ *"Chưa thấy hình cần tìm? Nhập mô tả để tạo bằng AI (2 credits)"* ngay trong modal, gọi `POST /lectures/{id}/images` cho slide đang chọn
  - [ ] Review PR: Đính kèm ảnh chụp modal trên cả giao diện Sáng và Tối, kiểm tra chọn hình từ kho cập nhật khung 16:9 ngay lập tức không trừ credit

---

### `[PR-LIB-07]` Bộ test tích hợp trọn vòng quay Cache Hit / Cache Miss & Ẩn hình lỗi của Kho Element
- **Labels**: `backend`, `testing`, `P1`, `Size-S` (1.5h · ~160 dòng)
- **Blocked by**: `PR-LIB-04`, `PR-LIB-05`
- **Nhánh Git**: `test/pr-lib-07-element-library-e2e-tests`
- **Giải thích bối cảnh & Lý do**:
  Đảm bảo toàn bộ chu trình tích lũy tài sản hình ảnh hoạt động chính xác: bài đầu sinh mới, bài hai dùng lại không tốn GPU, Admin ẩn hình xấu thì bài ba để khung chờ thay vì dùng lại hình đó.
- **File chạm tới**:
  - `apps/api/tests/test_element_library.py` *(mới)*
- **Checklist triển khai & Review PR**:
  - [x] Kịch bản 1 (Miss → Hit): Giáo viên bấm tạo hình cho khái niệm `"cấu tạo ti thể"` thì `ImageGenService` chạy và lưu DB (`usage_count = 1`); bài thứ hai soạn slide cùng khái niệm thì tự gắn bản ghi cũ, mock `ImageGenService` không bị gọi thêm, `usage_count` tăng lên `2`
  - [x] Kịch bản 2 (Kiểm duyệt Admin): Admin gọi `PATCH /api/v1/admin/elements/{id}` đổi `status = "hidden"` → `GET /api/v1/elements` không còn trả ra hình đó và bài soạn sau để khung chờ, không gọi `ImageGenService`
  - [x] Kịch bản 3 (Tính phí): Chọn gắn `visual_element_id` có sẵn không phát sinh giao dịch trừ credit; tạo hình mới qua lần chạy `image` trừ đúng `2 credits`
  - [ ] Review PR: Toàn bộ bộ test chạy xanh với `uv run pytest` mà không cần mạng hay GPU thật

---

## Track 6: Tích Hợp & Tối Ưu Model AI Thật Trên Runpod Serverless (6 Thẻ)

### `[PR-AI-01]` Chuyển Dockerfile `image_worker` & `tts_worker` sang Base Image `runpod/pytorch` giảm Cold Start ✅
- **Labels**: `ai-runpod`, `devops`, `P1`, `Size-S` (1.5h · ~85 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `perf/pr-ai-01-runpod-cached-base-images`
- **Giải thích bối cảnh & Lý do**:
  Theo mục 5 của [07-technical-challenges-and-solutions.md](07-technical-challenges-and-solutions.md), việc dùng `nvidia/cuda` gốc rồi tự `pip install torch` tạo ra layer mới nặng ~3.5 GB làm Cold Start trên Runpod kéo dài ~60 giây. Đổi sang base image chính thức `runpod/pytorch` để tận dụng layer có sẵn trên máy chủ Runpod, mục tiêu là bật container dưới 12 giây. Dùng bản CUDA 12.8.1 + torch 2.8 vì `VieNeu-TTS-v3-Turbo` cần CUDA từ 12.8 (xem [ADR 007](decisions/007-ai-model-choices.md)).
- **File chạm tới**:
  - `infra/runpod/image_worker/Dockerfile`
  - `infra/runpod/tts_worker/Dockerfile`
  - `infra/runpod/README.md`
- **Checklist triển khai & Review PR**:
  - [x] Đổi lệnh `FROM` của cả 2 worker sang tag cố định `runpod/pytorch:3.1.1-cu1281-torch280-ubuntu2404`; bỏ cài lại `torch`, `torchaudio` và bỏ cài `python3.11` qua `apt` vì base image đã có sẵn
  - [x] Cấu hình biến môi trường `HF_HOME` để tự động nhận diện thư mục `/runpod-volume/huggingface-cache` khi bật tính năng *Cached Models* của Runpod
  - [x] Cập nhật hướng dẫn bật *Cached Models* và cách chọn máy hỗ trợ CUDA 12.8 trở lên trong `infra/runpod/README.md`
  - [x] Review PR: Kiểm tra `docker build --platform=linux/amd64` thành công, `torch.__version__` trong image vẫn là 2.8, kích thước layer mới nhẹ hơn rõ rệt và ghi lại thời gian cold start đo được

---

### `[PR-AI-02]` Gia cố chống tràn VRAM, Khóa kích thước & Nghiệm thu `FLUX.2-klein-4B` thật trên Runpod
- **Labels**: `ai-runpod`, `P1`, `Size-S` (2h · ~100 dòng)
- **Blocked by**: `PR-AI-01`, `PR-LIB-01`
- **Nhánh Git**: `feat/pr-ai-02-flux-worker-hardening`
- **Giải thích bối cảnh & Lý do**:
  `FLUX.1-schnell` nặng khoảng 33,5 GB nên không nạp hết được lên card 24 GB; dự án chuyển sang `FLUX.2-klein-4B` (khoảng 13 GB VRAM, xem [ADR 007](decisions/007-ai-model-choices.md)). Khi đưa `image_worker` lên card 24 GB VRAM (`ADA_24` / RTX 4090), cần chặn các tham số kích thước bất thường làm tràn VRAM (`OutOfMemoryError`) gây chết worker và đảm bảo dọn cache CUDA sạch sẽ giữa các job.
- **File chạm tới**:
  - `infra/runpod/image_worker/handler.py` & `Dockerfile`
  - `apps/api/app/core/config.py` & `.env.example`
- **Checklist triển khai & Review PR**:
  - [x] Đổi `FluxPipeline` sang `Flux2KleinPipeline` với `black-forest-labs/FLUX.2-klein-4B` (4 bước, `guidance_scale=1.0`), ghim phiên bản `diffusers` có pipeline này; đổi giá trị mặc định của `IMAGE_MODEL_ID` và `IMAGE_GEN_MODEL`
  - [x] Giới hạn `width` và `height` nằm trong khoảng `256..1280` và tự làm tròn về bội số của `16` (yêu cầu bắt buộc của kiến trúc DiT trong FLUX)
  - [x] Bọc lời gọi `pipe(...)` trong `torch.inference_mode()` và bắt riêng `torch.cuda.OutOfMemoryError` → tự gọi `torch.cuda.empty_cache()` rồi trả JSON lỗi gọn để worker vẫn sống nhận job kế tiếp
  - [ ] Build, đẩy image lên registry và chạy kiểm thử thực tế trên Runpod Serverless với `IMAGE_GEN_MOCK_MODE=false` cho cả ảnh cảnh nền và ảnh sticker tách nền `RGBA`
  - [ ] Review PR: Đính kèm log thời gian phản hồi thực tế ở trạng thái warm (<5 giây/ảnh) và ảnh mẫu sinh ra vào mô tả PR

---

### `[PR-AI-03]` Tích hợp Model TTS tiếng Việt thật (`VieNeu-TTS-v3-Turbo`) vào `tts_worker` ✅
- **Labels**: `ai-runpod`, `P0`, `Size-L` (2.5h · ~180 dòng)
- **Blocked by**: `PR-AI-01`
- **Nhánh Git**: `feat/pr-ai-03-real-vietnamese-tts-worker`
- **Giải thích bối cảnh & Lý do**:
  Hiện tại hàm `_synthesize_pcm()` trong `infra/runpod/tts_worker/handler.py` mới là khung mẫu trả mảng âm thanh im lặng (`np.zeros`). Cần cắm model đọc giọng tiếng Việt tự nhiên (hỗ trợ tốt thuật ngữ tiếng Anh xen kẽ) để xuất video bài giảng thật. Dự án chọn `pnnbao-ump/VieNeu-TTS-v3-Turbo` (48 kHz, Apache 2.0, xem [ADR 007](decisions/007-ai-model-choices.md)).
- **File chạm tới**:
  - `infra/runpod/tts_worker/Dockerfile`
  - `infra/runpod/tts_worker/handler.py`
- **Checklist triển khai & Review PR**:
  - [x] Nghe thử trên CPU vài câu bài giảng có thuật ngữ tiếng Anh và công thức trước khi thuê GPU; không đạt thì so với `openbmb/VoxCPM2`
  - [x] Cài thư viện `vieneu` và nạp sẵn `pnnbao-ump/VieNeu-TTS-v3-Turbo` ở cấp module (ngoài hàm `handler`) để giữ nóng trong VRAM giữa các lượt gọi
  - [x] Ánh xạ bảng mã giọng (`vi-female-1`, `vi-male-1`, `en-female-1`) sang giọng dựng sẵn của model, trả đúng `sample_rate` 48000 và hỗ trợ tham số tốc độ đọc `speed` (`0.75..1.5`), chuẩn hóa âm lượng đầu ra tránh bị rè (clipping)
  - [x] Chia câu dài thành các mệnh đề ngắn khi tổng hợp rồi nối mượt kèm khoảng nghỉ tự nhiên `150ms` để tránh hụt hơi ở đoạn văn dài >120 từ
  - [ ] Review PR: Đính kèm file âm thanh WAV mẫu đọc thử 1 đoạn bài giảng CNTT có trộn từ tiếng Anh (*"Cơ chế Self-Attention trong Transformer..."*) nghe rõ, tự nhiên

---

### `[PR-AI-04]` Phụ đề khớp giọng đọc theo từng câu
- **Labels**: `ai-runpod`, `design-system`, `P2`, `Size-M` (2.5h · ~190 dòng)
- **Blocked by**: `PR-AI-03`
- **Nhánh Git**: `feat/pr-ai-04-sentence-captions`
- **Giải thích bối cảnh & Lý do**:
  Hiện `LectureComposition.tsx` chia đều thời gian của slide cho các dòng phụ đề, nên câu ngắn hiện quá lâu và câu dài bị chuyển sớm. Đọc từng câu thì biết chính xác câu nào bắt đầu và kết thúc lúc nào.
- **Quyết định (2026-12-29)**: không dùng `WhisperX` vì model căn tiếng Việt mặc định cấm dùng thương mại ([ADR 007](decisions/007-ai-model-choices.md)). Cách làm ở [07, mục 3](07-technical-challenges-and-solutions.md).
- **File chạm tới**:
  - `infra/runpod/tts_worker/handler.py`
  - `packages/design-system/src/types/slide.ts` & `apps/api/app/media/slide_spec.py`
  - `apps/api/app/media/tts.py`, `apps/api/app/domains/lectures/narration.py` & `apps/api/app/workers/runs/video.py`
  - `packages/design-system/src/video/LectureComposition.tsx`
- **Checklist triển khai & Review PR**:
  - [ ] Thêm trường tùy chọn `captions?: Array<{ text: string; start: number; end: number }>` vào `SlideSpec` ở cả TypeScript và Python
  - [ ] Backend tách câu từ lời đọc gốc, gửi cả danh sách trong một job; `tts_worker` đọc từng câu và trả `segments` theo âm thanh đã đổi tốc độ. Worker vẫn nhận job kiểu cũ chỉ có `text`
  - [ ] Lưu `captions` cạnh file âm thanh để lần dựng sau dùng lại; `audio_hash` và phí cập nhật video không đổi
  - [ ] `LectureComposition.tsx` chọn câu theo `currentTime = frame / fps`; không có `captions` thì chia theo số câu như hiện nay
  - [ ] Viết test: phụ đề hiện chữ gốc chứ không phải chữ đã chuẩn hóa; âm thanh cũ không có `captions` vẫn dựng được video; dựng lại không gọi TTS thì vẫn có `captions`
  - [ ] Review PR: Nghe thử bản đọc từng câu so với đọc cả đoạn, giọng không bị rời rạc

---

### `[PR-AI-05]` Giữ LLM còn nóng bằng cấu hình endpoint Runpod, không ping GPU
- **Labels**: `ai-runpod`, `docs`, `P2`, `Size-S` (1h)
- **Blocked by**: Không
- **Nhánh Git**: `fix/owner-decisions-packs-admin-limits`
- **Giải thích bối cảnh & Lý do**:
  Từ lúc tải xong tài liệu tới lúc bấm soạn dàn ý thường cách nhau 10–25 giây. Lúc tải lên LLM đã chạy để tóm tắt mục, nên chỉ cần worker đừng tắt quá sớm là lần gọi sau không phải khởi động lại.
- **Quyết định (2026-12-25)**: bỏ hẳn việc ping GPU.
  - `GET /health` chỉ trả số liệu job và worker ([operation reference](https://docs.runpod.io/serverless/endpoints/operation-reference)); Runpod bật worker khi có request cần xử lý ([overview](https://docs.runpod.io/serverless/overview)). Ping vì vậy nhiều khả năng không đánh thức được gì, còn gửi job thật thì tốn tiền mỗi lần tải lên.
  - Endpoint LLM đặt [idle timeout](https://docs.runpod.io/serverless/endpoints/endpoint-configurations#idle-timeout) **60 giây**, bật FlashBoot và Cached Models, workers min 0. 60 giây là ước tính, đo lại ở `PR-AI-06`. Worker chờ vẫn bị [tính tiền](https://docs.runpod.io/serverless/pricing).
  - Lúc demo tạm đặt 1 worker luôn bật, xong thì trả về 0.
- **File chạm tới**:
  - `apps/api/app/core/runpod.py`, `apps/api/app/domains/materials/router.py` (xóa TODO)
  - `infra/runpod/README.md`, `spec/07-technical-challenges-and-solutions.md`
- **Checklist triển khai & Review PR**:
  - [x] Job Runpod bị bỏ dở được hủy, lỗi tạm thời khi hỏi trạng thái được thử lại, mỗi job gửi kèm `policy.executionTimeout` và `policy.ttl` (`core/runpod.py`)
  - [x] Bỏ kế hoạch viết hàm ping, ghi cấu hình endpoint LLM vào `infra/runpod/README.md`
  - [ ] Đặt cấu hình trên cho endpoint LLM thật (làm tay trên Runpod)

---

### `[PR-AI-06]` Nghiệm thu đầu–cuối với vLLM `Qwen/Qwen4-35B-A3B-FP8` thật cho cả Soạn bài & Vision OCR
- **Labels**: `ai-runpod`, `testing`, `P1`, `Size-M` (2h · ~90 dòng)
- **Blocked by**: `PR-PIPE-01`, `PR-PIPE-04`
- **Nhánh Git**: `test/pr-ai-06-live-qwen4-smoke-script`
- **Giải thích bối cảnh & Lý do**:
  Kiểm chứng thực tế toàn bộ prompt soạn dàn ý, sinh `SlideElement`, chấm điểm kiểm tra chéo và đọc ảnh công thức Toán trên model thật `Qwen/Qwen4-35B-A3B-FP8` chạy vLLM trên Runpod. Bản FP8 chiếm 39,7 GB VRAM nên cần xác nhận card 48 GB có đủ chỗ (xem [ADR 007](decisions/007-ai-model-choices.md)).
- **File chạm tới**:
  - `apps/api/scripts/verify_live_llm.py` *(mới)*
  - `infra/runpod/README.md` (cập nhật tham số `--reasoning-parser` và `--structured-outputs-config.backend xgrammar` đã kiểm chứng)
  - `apps/api/app/core/config.py` & `.env.example`
- **Checklist triển khai & Review PR**:
  - [ ] Chạy bản FP8 trên L40S 48 GB với `MAX_MODEL_LEN=32768`, ghi lại VRAM và RAM thực tế; tràn thì chuyển sang H100. Đổi giá trị mặc định của `LLM_MODEL` theo bản đã chạy được
  - [ ] Đo cold start và khoảng cách thật giữa các lần gọi LLM trong một buổi soạn bài, rồi chỉnh idle timeout 60 giây đang ước tính ở `PR-AI-05`
  - [x] Viết script kiểm tra tự động `apps/api/scripts/verify_live_llm.py` (chỉ chạy thủ công khi cấu hình `.env` thật, không chạy trong CI): gửi thử 1 ảnh công thức Toán qua `OCRService` và 1 tài liệu ngắn 3 mục `sec_01..sec_03` qua `LectureComposer`
  - [ ] Tinh chỉnh lại câu chữ trong system prompt (nếu cần) để điểm `PedagogicalCritic` ổn định và trích dẫn `[sec_XX]` khớp 100%
  - [ ] Review PR: Đính kèm kết quả JSON `SlideDeckSpec` sinh ra từ endpoint thật vào mô tả PR để cả nhóm cùng đánh giá chất lượng câu chữ tiếng Việt

---

## Track 7: Tối Ưu RAM Chromium, CI/CD & Vận Hành Production (6 Thẻ)

### `[PR-OPS-01]` Giới hạn 60% mức ngốn RAM của Headless Chromium trong `apps/renderer` & Docker
- **Labels**: `devops`, `design-system`, `P0`, `Size-S` (1h · ~65 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `perf/pr-ops-01-remotion-chromium-memory-caps`
- **Giải thích bối cảnh & Lý do**:
  Theo mục 4 của [07-technical-challenges-and-solutions.md](07-technical-challenges-and-solutions.md), mặc định `renderMedia()` của Remotion lấy tới 50% tổng RAM máy chủ làm cache media và Docker chỉ cấp 64 MB `/dev/shm` khiến Chromium dễ crash ngang trên VPS 8 GB RAM.
- **File chạm tới**:
  - `apps/renderer/src/server.ts`
  - `docker-compose.yml`
  - `docker-compose.prod.yml`
- **Checklist triển khai & Review PR**:
  - [ ] Trong `apps/renderer/src/server.ts`, cấu hình rõ `concurrency: 2`, `mediaCacheSizeInBytes: 256 * 1024 * 1024` (256 MB) và `chromiumOptions: { disableWebSecurity: true, gl: "swiftshader", args: ["--disable-dev-shm-usage", "--no-zygote"] }`
  - [ ] Thêm `shm_size: "1gb"` cho service `renderer` trong cả `docker-compose.yml` và `docker-compose.prod.yml`
  - [ ] Review PR: Chạy xuất thử 1 video MP4 1080p và theo dõi `docker stats` xác nhận mức RAM đỉnh của container `renderer` giữ ổn định dưới 2.2 GB

---

### `[PR-OPS-02]` Mở rộng `/health` kiểm tra DB/Redis & Khóa `mem_limit` + `healthcheck` cho Production
- **Labels**: `devops`, `backend`, `P1`, `Size-S` (1.5h · ~100 dòng)
- **Blocked by**: `PR-OPS-01`
- **Nhánh Git**: `feat/pr-ops-02-prod-healthchecks-and-mem-limits`
- **Giải thích bối cảnh & Lý do**:
  Trong `docker-compose.prod.yml`, hiện mới chỉ có `postgres` và `redis` khai báo `healthcheck`. Cần bổ sung kiểm tra sức khỏe và đặt trần RAM (`mem_limit`) cho từng container ứng dụng để nếu 1 file video quá nặng làm phình RAM thì chỉ riêng `renderer` tự khởi động lại chứ không kéo sập PostgreSQL hay FastAPI.
- **File chạm tới**:
  - `apps/api/app/main.py`
  - `docker-compose.prod.yml`
- **Checklist triển khai & Review PR**:
  - [x] Mở rộng `GET /health` của FastAPI thêm tùy chọn kiểm tra nhanh `SELECT 1` trên Postgres và `PING` trên Redis (trả `503` nếu đứt kết nối hạ tầng lõi)
  - [x] Bổ sung `healthcheck` trong `docker-compose.prod.yml`: với `api` dùng `curl -fsS http://127.0.0.1:8000/health`; với `renderer` (`node:22-bookworm-slim` không cài `curl`/`wget`) và `web` (`node:22-alpine`) dùng `node -e "fetch('http://127.0.0.1:4000/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"` (và cổng `:3000` cho `web`, dùng `127.0.0.1` tránh lỗi phân giải IPv6 `::1` trên Alpine)
  - [x] Đặt `mem_limit` hợp lý cho cấu hình VPS 8 GB RAM (`renderer: 3000m`, `api: 1536m`, `worker: 1536m`, `web: 512m`)
  - [ ] Review PR: Chạy `docker compose -f docker-compose.prod.yml config -q` hợp lệ không báo lỗi cú pháp Compose

---

### `[PR-OPS-03]` Thiết lập GitHub Actions CI tự kiểm tra Lint, Typecheck, Test & Docker trên mỗi PR ✅
- **Labels**: `devops`, `testing`, `P0`, `Size-S` (1.5h · ~110 dòng)
- **Blocked by**: `PR-TEST-01`
- **Nhánh Git**: `ci/pr-ops-03-github-actions-pipeline`
- **Giải thích bối cảnh & Lý do**:
  Khi cả nhóm cùng mở hàng chục PR nhỏ từ bảng Trello, phải có tích xanh CI tự động kiểm tra để người review không mất thời gian bắt lỗi cú pháp, lỗi kiểu TypeScript hay thiếu biến import.
- **File chạm tới**:
  - `.github/workflows/ci.yml` *(mới)*
  - `pnpm-lock.yaml` *(sinh mới & commit vào Git)*
  - `apps/api/uv.lock` *(sinh mới & commit vào Git)*
- **Checklist triển khai & Review PR**:
  - [x] Sinh và commit `pnpm-lock.yaml` (ở thư mục gốc) cùng `apps/api/uv.lock` để khóa cứng phiên bản thư viện đồng nhất giữa máy dev, CI và Docker
  - [x] Tạo job 1 (`backend`): bật service container `pgvector/pgvector:pg16` + `redis:7-alpine`, cài `uv`, chạy `uv sync --frozen`, `uv run ruff check app`, `uv run alembic upgrade head` và `uv run pytest`
  - [x] Tạo job 2 (`frontend-and-renderer`): cài Node 22 + `pnpm@10`, chạy `pnpm install --frozen-lockfile`, `pnpm typecheck` và `pnpm build:web`
  - [x] Tạo job 3 (`compose-validate`): sao chép `.env.example` → `.env` và chạy `docker compose config -q` cho cả 2 file compose
  - [x] Bật cache cho `uv` và `pnpm` để tổng thời gian chạy CI hoàn tất trong dưới 3 phút
  - [x] Review PR: PR này chính là bài test thực tế — chỉ merge khi cả 3 job trên tab *Actions* của PR đều hiện tích xanh!

---

### `[PR-OPS-04]` Script Sao lưu PostgreSQL tự động lên Cloudflare R2 & Hướng dẫn Phục hồi (`pg_restore`)
- **Labels**: `devops`, `P1`, `Size-S` (1.5h · ~110 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `feat/pr-ops-04-r2-postgres-backup-script`
- **Giải thích bối cảnh & Lý do**:
  Dữ liệu tài khoản, sổ cái `credit_transactions`, gói môn học và kho `visual_elements` nằm toàn bộ trong PostgreSQL trên VPS. Cần script tự động nén bản sao lưu mỗi ngày đẩy lên bucket R2 riêng để an toàn tuyệt đối nếu ổ đĩa VPS gặp sự cố.
- **File chạm tới**:
  - `infra/vps/backup-db.sh` *(mới)*
  - `Makefile` (thêm target `backup-db`)
  - `spec/08-local-dev-and-deployment.md`
- **Checklist triển khai & Review PR**:
  - [ ] Viết `infra/vps/backup-db.sh` bật `set -euo pipefail`, chạy `pg_dump -Fc` xuất bản nén kèm nhãn thời gian UTC (`lecture_db_YYYYMMDD_HHMMSS.dump`)
  - [ ] Đẩy file backup lên prefix `backups/postgres/` trên S3/Cloudflare R2 (qua AWS CLI / `rclone` hoặc container `minio/mc`) và tự động dọn các bản cũ quá `BACKUP_RETENTION_DAYS` (mặc định 14 ngày)
  - [ ] Ghi rõ câu lệnh khôi phục `pg_restore` từng bước vào `spec/08-local-dev-and-deployment.md`
  - [ ] Review PR: Chạy thử dump và `pg_restore` vào một DB nháp local xác nhận khôi phục nguyên vẹn cả các cột `Vector(1024)` của `pgvector`

---

### `[PR-OPS-05]` Gia cố Bảo mật `Caddyfile` Production (SSE Streaming, Giới hạn Upload & Security Headers)
- **Labels**: `devops`, `P1`, `Size-S` (1h · ~75 dòng)
- **Blocked by**: Không
- **Nhánh Git**: `feat/pr-ops-05-caddyfile-hardening`
- **Giải thích bối cảnh & Lý do**:
  Tinh chỉnh cấu hình reverse proxy Caddy trên VPS để luồng SSE không bao giờ bị giữ đệm (buffering), khóa kích thước body khớp với ngưỡng 25 MB của ứng dụng và bổ sung các header bảo mật chuẩn web.
- **File chạm tới**:
  - `infra/vps/Caddyfile`
  - `spec/08-local-dev-and-deployment.md` (bổ sung mẫu JSON cấu hình CORS cho bucket Cloudflare R2)
- **Checklist triển khai & Review PR**:
  - [ ] Đảm bảo route `/api/v1/lectures/*/stream` tắt nén và bật `flush_interval -1` để từng chunk SSE bay về trình duyệt tức thì
  - [ ] Khai báo `request_body { max_size 26MB }`, bật nén `encode zstd gzip` cho tài nguyên tĩnh và thêm bộ header an toàn (`X-Content-Type-Options nosniff`, `Referrer-Policy strict-origin-when-cross-origin`, `X-Frame-Options SAMEORIGIN`)
  - [ ] Ghi sẵn đoạn cấu hình CORS chuẩn cho Cloudflare R2 (cho phép `GET`, `HEAD` và `Range` header để trình phát `<video>` tua mượt trên Safari/iOS!)
  - [ ] Review PR: Kiểm tra cú pháp bằng `docker run --rm -v ./infra/vps/Caddyfile:/etc/caddy/Caddyfile caddy:2-alpine caddy validate --config /etc/caddy/Caddyfile`

---

### `[PR-OPS-06]` Script Smoke Test tự động kiểm tra Sức khỏe sau mỗi đợt Deploy Production
- **Labels**: `devops`, `testing`, `P2`, `Size-S` (1.5h · ~120 dòng)
- **Blocked by**: `PR-OPS-02`
- **Nhánh Git**: `test/pr-ops-06-post-deploy-smoke-test`
- **Giải thích bối cảnh & Lý do**:
  Sau mỗi lần chạy `make prod-up` cập nhật phiên bản mới trên VPS, team cần một lệnh kiểm tra tự động trong 20 giây để chắc chắn HTTPS, đăng nhập, kết nối R2 và luồng SSE đều thông suốt trước khi thông báo cho người dùng.
- **File chạm tới**:
  - `infra/vps/smoke-test.sh` *(mới)*
  - `Makefile` (thêm target `smoke-test`)
- **Checklist triển khai & Review PR**:
  - [x] Viết script kiểm tra tuần tự 5 bước bằng `curl`: (1) Trang chủ Web trả `200`, (2) `/health` của API báo DB & Redis khỏe, (3) `GET /api/v1/packs` trả đủ danh sách gói môn học, (4) Đăng nhập bằng tài khoản test lấy được JWT, (5) `GET /api/v1/credits` trả số dư hợp lệ
  - [x] In kết quả từng bước rõ ràng (`[PASS]` / `[FAIL]`) và trả mã thoát `!= 0` ngay nếu có bước thất bại
  - [ ] Review PR: Chạy thử `make smoke-test` chống vào stack Docker local đang bật (`http://localhost:3000` / `:8000`) thấy cả 5 bước `[PASS]`

---

## Gợi Ý Kế Hoạch Kéo Thẻ Trello Theo 6 Sprint (Dành cho nhóm 2–4 người)

### Sprint 1 — Khóa chặt Nền tảng, CI & Sửa trải nghiệm sát sườn (13 Thẻ)
- **Backend**: `PR-CORE-06` → `PR-TEST-01` → `PR-TEST-02` → `PR-TEST-03` → `PR-TEST-04` → `PR-CORE-02`
- **Frontend & Design System**: `PR-FE-01` → `PR-FE-02` → `PR-FE-04` → `PR-FE-05`
- **DevOps & Renderer**: `PR-OPS-01` → `PR-OPS-03` → `PR-OPS-02`
- **Song song**: phỏng vấn 3–5 giáo viên (mục 8 của [11-user-flow.md](11-user-flow.md))

### Sprint 2 — Backend của luồng mới, tới slide đứng lớp (18 Thẻ)
- **Nền dữ liệu**: `PR-FLOW-01` → `PR-FLOW-02` → `PR-CORE-05` → `PR-FLOW-10` → `PR-FLOW-13`
- **Dàn ý tới slide**: `PR-FLOW-03` → `PR-FLOW-12` → `PR-FLOW-04` → `PR-FLOW-05` → `PR-FLOW-11`
- **Hình, PowerPoint, dùng lại**: `PR-PIPE-10` → `PR-PIPE-08` → `PR-PIPE-07` → `PR-FLOW-09`
- **Hình khoa học**: `PR-PIPE-11` → `PR-PIPE-12` → `PR-PIPE-13` → `PR-PIPE-14`

### Sprint 3 — Giao diện của luồng mới & nhánh video (15 Thẻ)
- **Web tới slide đứng lớp**: `PR-FE-10` → `PR-FE-03` → `PR-FE-11` → `PR-FE-12` → `PR-FE-06` → `PR-FE-07` → `PR-FE-13` → `PR-FE-16` → `PR-FE-17`
- **Nhánh video**: `PR-PIPE-05` → `PR-FLOW-06` → `PR-FLOW-07` → `PR-FLOW-08` → `PR-FE-14` → `PR-FE-15`
- **Điều kiện kết thúc**: giáo viên đi trọn từ bước 1 tới trình chiếu và gửi video trên web mới

### Sprint 4 — Độ bền Backend & Mở khung Design System môn học (9 Thẻ)
- **Backend Pipeline**: `PR-TEST-05` → `PR-CORE-01` → `PR-CORE-03` → `PR-CORE-04` → `PR-PIPE-06`
- **Frontend & Design System**: `PR-FE-08` → `PR-DS-01` → `PR-DS-02` → `PR-DS-03`

### Sprint 5 — Hoàn chỉnh Bộ `SlideElement` các nhóm môn & Cắm Model Runpod thật (15 Thẻ)
- **Design System & Remotion**: `PR-DS-04` → `PR-DS-05` → `PR-DS-06` → `PR-DS-07` → `PR-DS-08` → `PR-DS-09`
- **Backend Tài liệu lớn**: `PR-PIPE-01` → `PR-PIPE-02` → `PR-PIPE-03` → `PR-PIPE-04`
- **AI Runpod**: `PR-AI-01` → `PR-LIB-01` → `PR-AI-02` → `PR-AI-03` → `PR-AI-06`

### Sprint 6 — Vận hành Kho Visual Element AI Tái sử dụng & Đưa lên Production (13 Thẻ)
- **Kho Visual Element (`pgvector`)**: `PR-LIB-02` → `PR-LIB-03` → `PR-LIB-04` → `PR-LIB-05` → `PR-LIB-06` → `PR-LIB-07`
- **Hoàn thiện & Go-Live**: `PR-PIPE-09` → `PR-FE-09` → `PR-AI-04` → `PR-AI-05` → `PR-OPS-04` → `PR-OPS-05` → `PR-OPS-06`

### Sau Sprint 6 — Ba màn hình & trình sửa video (4 Thẻ)
- Làm `PR-AI-04` trước, rồi `PR-FE-18` song song với `PR-PIPE-16` và `PR-PIPE-17`, cuối cùng là `PR-FE-19`.
- **Điều kiện kết thúc**: giáo viên đi trọn ba màn hình, sửa được một từ đọc sai trước khi tạo video, và phụ đề vẫn hiện chữ chuẩn
