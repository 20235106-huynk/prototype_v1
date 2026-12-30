# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Quy tắc làm việc do chủ dự án đặt

### Không chạy tác vụ nặng trên máy local
- Test (pytest, typecheck, web build) chạy trên GitHub Actions hoặc máy Colab (CLI `colab`; xong việc thì `colab stop`).
- Docker image build bằng GitHub Actions (`app-images.yml`, `gpu-workers.yml`) hoặc trên Colab. Không chạy `make up`, `docker build`, `docker compose up --build` trên máy local.
- Tác vụ nặng khác (render video, tải model...) cũng không tự ý chạy trên máy local.

### Khi làm nhiều thẻ không có người giám sát
- Dùng subagent Opus 5.6 và Sonnet 5.6, mỗi agent một git worktree riêng. Truyền rõ `model` khi gọi agent.
- Xong một thẻ thì cập nhật thẻ đó trên board Trello.
- Sau mỗi vài nghìn dòng thay đổi, gọi một subagent Opus 5.6 effort `high` review: có lỗi không, có code smell không, có chỗ nào khó hiểu cho con người không.
- Lỗi review tìm ra phải được xác minh lại, rồi giao cho một subagent khác sửa.

### Khi thiếu thông tin hoặc không chắc
- Tra best practice trên internet để tham khảo trước khi làm. Áp dụng cho cả thẻ thiếu thông tin, thông tin cần xác minh và cách xử lý chưa chắc chắn.
- Không tự ý áp dụng cách giải quyết chưa chắc chắn hoặc chưa được xác minh.

## Lệnh

Lệnh Python chạy trong `apps/api` (dùng `uv`), lệnh `pnpm` chạy ở gốc repo. CI (`.github/workflows/ci.yml`) là chuẩn để đối chiếu.

```bash
# Cài đặt
pnpm install --frozen-lockfile
cd apps/api && uv sync --frozen

# Kiểm tra (đúng các bước CI chạy)
cd apps/api && uv run ruff check .
cd apps/api && uv run alembic upgrade head && uv run pytest
pnpm typecheck
pnpm build:web

# Một file test, hoặc lọc theo tên
cd apps/api && uv run pytest tests/test_credits.py
cd apps/api && uv run pytest tests/test_credits.py -k refund

# Migration mới sau khi sửa models.py
cd apps/api && uv run alembic revision --autogenerate -m "mo_ta"

# Chạy từng service: make dev-api | dev-worker | dev-renderer | dev-web
```

- Test backend cần PostgreSQL có `pgvector` (đã migrate) và Redis. `conftest.py` tự bật mock cho mọi model AI và dùng storage local.
- Test vẽ hình khoa học cần Tectonic; không cài thì được bỏ qua, trừ khi đặt `REQUIRE_TECTONIC=1` như CI. Test âm thanh cần FFmpeg, tương tự với `REQUIRE_FFMPEG=1`.
- Web và renderer chưa có test tự động, chỉ có typecheck và build.

## Kiến trúc

Giáo viên tải tài liệu lên → duyệt dàn ý → AI soạn slide → sửa slide → trình chiếu hoặc tải PowerPoint. Video có giọng đọc là nhánh tùy chọn phía sau. Slide là sản phẩm chính.

- `apps/api`: FastAPI và ARQ worker, chung một codebase và một Docker image. Nghiệp vụ ở `app/domains/<mảng>/`, tạo hình, tiếng, file ở `app/media/`.
- `apps/web`: Next.js, màn hình chia theo `src/features/`, gọi API qua `src/lib/api/`.
- `apps/renderer`: dịch vụ Remotion xuất MP4. Lỗi thì worker chuyển sang `media/ffmpeg_fallback.py`.
- `packages/design-system`: kiểu dữ liệu, bảng màu và `SlideCanvas`, dùng chung cho web và renderer.
- `infra/vast`: máy GPU thuê trên Vast.ai cho giọng đọc và OCR, bật bằng `make gpu-up` (ADR 010, 011). LLM và tạo hình gọi API (ADR 009).

### Lần chạy AI (run)
Mọi việc AI trên một bài giảng là một `LectureJob` có `kind`: `outline`, `slides`, `slide_rewrite`, `image`, `narration`, `video`.

1. Route gọi `start_run` (`domains/lectures/runs.py`): khóa dòng user, kiểm tra điều kiện, tạo job và trừ credit trong một giao dịch, rồi mới đưa vào hàng đợi.
2. Worker chạy `workers/runs/<kind>.py`, hàm được bọc bởi `@lecture_run` (`workers/common.py`): lỗi hoặc quá giờ thì đặt `failed` và hoàn tiền. Gọi `update_progress` trước mỗi chặng tốn tiền, vì nó dừng lần chạy đã bị hủy.
3. Kết quả chỉ được ghi vào bài qua `finish_run`, trong cùng giao dịch đặt `completed`. Lần chạy lỗi không làm đổi nội dung cũ.
4. Tiến độ đi qua Redis pub/sub tới SSE của bài giảng. `workers/reaper.py` thu hồi và hoàn tiền job bị treo.

Quy tắc phải giữ:
- Mỗi bài chỉ có một lần chạy hoạt động (partial unique index trong DB).
- Không sửa thẳng `credit_balance`; luôn qua `CreditService`, hoàn tiền có `idempotency_key`.
- Thứ tự khóa trong `finish_run` là job → lecture → user. Tạo job thì khóa user trước.

### Nội dung bài giảng
- Tài liệu được chia thành mục `sec_XX`; slide trích dẫn các mã này để kiểm tra chéo, chống bịa nguồn.
- `lectures.deck_json` là `SlideDeckSpec`. `content_version` chống ghi đè: gửi bản cũ thì nhận `409`.
- Các trường `*_source_hash` cho biết dàn ý, slide hay lời đọc đã cũ so với phần đứng trước.
- Client không gửi URL media; máy chủ giữ key và điền URL khi trả về.

### Những thứ phải sửa đồng thời
- Kiểu slide: `packages/design-system/src/types/` và `apps/api/app/media/slide_spec.py`.
- Màu slide: chỉ ở `packages/design-system/src/tokens/themes.json`, cả TypeScript và Python đều đọc file này.
- Giao diện slide: `SlideCanvas.tsx` dùng cho web và video; `media/slide_renderer.py` (HTML, PNG) và `media/pptx_exporter.py` là các bản vẽ riêng.
- Model mới phải được export ở `app/domains/__init__.py` thì Alembic mới thấy.
- Biến môi trường mới: `core/config.py` và `.env.example`.

### Hình khoa học
Vẽ bằng TikZ từ thông số trong `media/figures/`: AI chỉ chọn loại hình và lấy thông số, code và SymPy tính toán (ADR 006).

## Quy ước
- `spec/11-user-flow.md` là căn cứ về luồng sử dụng, mức phí và trạng thái: đổi những thứ này thì sửa file đó trước. `spec/README.md` là mục lục các tài liệu còn lại.
- Backlog ở `spec/10-implementation-tasks.md`: một thẻ là một nhánh và một PR nhỏ. Tìm việc còn lại của thẻ bằng `git grep "TODO(PR-FLOW-07)"`. File trong thẻ có thể đã đổi chỗ, xem bảng ở mục "Bộ khung đã có sẵn trong code".
- Migration Alembic chỉ được có một head; số thứ tự dành cho từng thẻ ghi trong `spec/10`.
- Tên môn, lớp, yêu cầu cần đạt và chương trình dạy nằm trong dữ liệu sửa được (`standards/defaults.json`, bảng `curricula`), không viết cứng trong code hay prompt.
- Chú thích trong code và chữ trên giao diện viết bằng tiếng Việt; commit và PR viết bằng tiếng Anh.
