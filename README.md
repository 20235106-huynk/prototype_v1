# AI Lecture Studio

Ứng dụng web giúp giáo viên chuyển đổi tài liệu sẵn có (`.pdf`, `.docx`, `.pptx`, bộ nhiều ảnh chụp trang sách, `.md`, `.txt`) và bảng chương trình dạy (`.xlsx`, `.docx`, `.pdf`) thành **bộ slide để đứng lớp**, và khi cần thì thêm **video bài giảng có giọng đọc** để gửi học sinh.

Dự án được thiết kế theo mô hình tiết kiệm chi phí: chạy phần lõi trên CPU VPS thông thường, lưu trữ media trên Cloudflare R2 (không tốn phí egress khi xem video) và chỉ thuê GPU trên Vast.ai khi cần giọng đọc hoặc đọc sách scan.

> **Trạng thái:** backend của luồng giáo viên ([spec/11](spec/11-user-flow.md)) đã chạy từ tạo bài, dàn ý, soạn và sửa slide, vẽ hình khoa học, tạo hình AI, tải PowerPoint tới lời đọc, dựng video và API link chia sẻ. Trang xem của học sinh và xóa bài chưa viết: bấm vào sẽ báo "đang được xây dựng" kèm mã thẻ cần làm. Giao diện web mới có bản cơ bản của từng bước. Chất lượng soạn bài với LLM thật chưa nghiệm thu (`PR-AI-06`).

---

## Mục lục

- [Tech Stack](#tech-stack)
- [Kiến trúc tổng quan](#kiến-trúc-tổng-quan)
- [Bắt đầu nhanh (Docker Compose)](#bắt-đầu-nhanh-docker-compose)
- [Chạy local để debug từng service](#chạy-local-để-debug-từng-service)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Biến môi trường & Chế độ Mock](#biến-môi-trường--chế-độ-mock)
- [Các lệnh thường dùng](#các-lệnh-thường-dùng)
- [Quy ước code trong team](#quy-ước-code-trong-team)
- [Xử lý sự cố thường gặp](#xử-lý-sự-cố-thường-gặp)
- [Tài liệu kỹ thuật (`spec/`)](#tài-liệu-kỹ-thuật-spec)

---

## Tech Stack

| Thành phần | Công nghệ chính | Cổng local |
| :--- | :--- | :--- |
| **Web (`apps/web`)** | Next.js 15, React 19, TypeScript, Tailwind CSS v4 | `:3000` |
| **API (`apps/api`)** | Python 3.12+, FastAPI, SQLAlchemy (async), Alembic, SQLAdmin, `uv` | `:8000` |
| **Worker (`apps/api`)** | ARQ + Redis (xử lý pipeline soạn bài & xuất video nền) | — |
| **Renderer (`apps/renderer`)** | Node.js 22+, Express, Remotion 4, Chromium, KaTeX | `:4000` |
| **Design System (`packages/design-system`)** | React component & design tokens dùng chung cho Web + Video | — |
| **Database & Queue** | PostgreSQL 16 (`pgvector`), Redis 7 | `:5432`, `:6379` |
| **Object Storage** | MinIO (local) / Cloudflare R2 (production) | `:9000` / `:9001` |
| **AI (chạy thật)** | API OpenRouter (LLM, tạo hình), máy GPU thuê trên Vast.ai (giọng đọc, OCR) | — |

---

## Kiến trúc tổng quan

```mermaid
flowchart LR
    User["Trình duyệt"] --> Web["apps/web (Next.js :3000)"]
    Web -->|"REST / SSE"| API["apps/api (FastAPI :8000)"]
    API --> PG["PostgreSQL + pgvector"]
    API --> Redis["Redis (Queue / PubSub)"]
    API --> Storage["MinIO (local) / Cloudflare R2"]
    Redis --> Worker["ARQ Worker"]
    Worker --> PG
    Worker --> Storage
    Worker -->|"Render MP4"| Renderer["apps/renderer (Remotion :4000)"]
    Worker -->|"LLM / Image / TTS / OCR"| AI["Mock Mode / API / Vast.ai GPU"]
```

---

## Bắt đầu nhanh (Docker Compose)

**Yêu cầu:** Docker & Docker Compose (không cần cài GPU, Python hay Node nếu chỉ chạy bằng Docker).

```bash
git clone <repo-url>
cd prototype_v1
make up
```

Lệnh `make up` sẽ tự sao chép [.env.example](.env.example) thành `.env` (nếu chưa có), build image, chạy migration DB (`alembic upgrade head`), tạo tài khoản admin mặc định và khởi động toàn bộ dịch vụ.

### Các đường dẫn sau khi chạy thành công

| Dịch vụ | URL | Tài khoản mặc định |
| :--- | :--- | :--- |
| **Giao diện chính** | http://localhost:3000 | `admin@example.com` / `AdminPassword123!` |
| **Trang quản trị (SQLAdmin)** | http://localhost:8000/admin | Dùng tài khoản admin ở trên |
| **Swagger API Docs** | http://localhost:8000/docs | — |
| **MinIO Console** | http://localhost:9001 | `minioadmin` / `minioadmin` |
| **Remotion Renderer** | http://localhost:4000 (chỉ khi chạy `make dev-renderer`; `make up` không mở cổng) | Nội bộ (`REMOTION_API_TOKEN`, bắt buộc) |

Để xem log real-time:
```bash
make logs
```

Để tắt hệ thống:
```bash
make down
```

---

## Chạy local để debug từng service

Nếu muốn code/debug trực tiếp trên máy host với hot-reload:

**Yêu cầu bổ sung:**
- Node.js `22+` và `pnpm` `10.x`
- Python `3.12+` và `uv`

1. Cài dependencies:
   ```bash
   pnpm install
   cd apps/api && uv sync && cd ../..
   ```
2. Bật hạ tầng nền (Postgres, Redis, MinIO):
   ```bash
   make env
   docker compose up -d postgres redis minio minio-init
   ```
   Muốn vẽ hình khoa học thì cài thêm [Tectonic](https://github.com/tectonic-typesetting/tectonic/releases) 0.17.0, khai `TECTONIC_BIN` và `TECTONIC_CACHE_DIR` (một thư mục bạn ghi được) trong `.env`, rồi nạp gói LaTeX một lần (cần mạng, mất vài phút): `cd apps/api && uv run python -m app.media.figures.samples`.
3. Không cần sửa `.env`: địa chỉ trong đó đã là `localhost`. Nếu `.env` của bạn tạo từ trước và còn ghi `@postgres`, `redis://redis`, `minio:9000`, `renderer:4000`, hãy đổi các tên đó thành `localhost`.
4. Chạy migration & tạo admin:
   ```bash
   make migrate
   make seed-admin
   ```
5. Mở các terminal riêng cho từng service:
   ```bash
   make dev-api        # FastAPI --reload (:8000)
   make dev-worker     # ARQ worker, tự chạy lại khi sửa code
   make dev-renderer   # Remotion render server (:4000)
   make dev-web        # Next.js dev server (:3000)
   ```

   Đừng chạy cùng lúc với `make up` vì trùng cổng.
6. Muốn đặt breakpoint, mở thư mục gốc bằng VS Code, vào **Run and Debug** và chọn **API**, **Worker** hoặc **API + Worker** (thay cho `make dev-api`, `make dev-worker`). Với web, chạy `make dev-web` rồi chọn **Web (Chrome)**.

---

## Cấu trúc thư mục

```text
prototype_v1/
├── packages/
│   └── design-system/          # Gói dùng chung giữa Web và dịch vụ xuất Video
│       └── src/
│           ├── tokens/         # Bảng màu 4 giao diện slide (themes.json) & CSS tokens Sáng/Tối
│           ├── types/          # Kiểu dữ liệu TypeScript cho Slide và API
│           └── components/     # Khung vẽ slide 16:9 (SlideCanvas.tsx) dùng chung xem trước & MP4
│
├── apps/
│   ├── api/                    # Backend Python (FastAPI + PostgreSQL/pgvector + ARQ)
│   │   ├── alembic/            # Migration database
│   │   └── app/
│   │       ├── core/           # Config, DB, Redis, JWT, S3/R2 storage, Vast.ai client
│   │       ├── domains/        # Nghiệp vụ chia theo module:
│   │       │   ├── auth/       #   Đăng nhập, phân quyền, quản lý user
│   │       │   ├── credits/    #   Ví credit, lịch sử trừ/hoàn tiền
│   │       │   ├── materials/  #   Đọc tài liệu upload, OCR & tách mục lục tra cứu
│   │       │   └── lectures/   #   Gói môn học, luồng soạn bài & API SSE
│   │       ├── media/          # Gọi tạo ảnh, TTS, dựng HTML5/PNG & nối Remotion/FFmpeg
│   │       ├── workers/        # Job nền xử lý tạo bài & re-render video
│   │       ├── admin/          # Giao diện quản trị nội bộ (/admin)
│   │       └── cli.py          # Lệnh CLI quản lý user & cấp credit
│   │
│   ├── renderer/               # Dịch vụ Node.js (Remotion + Chromium) xuất MP4 (:4000)
│   └── web/                    # Giao diện người dùng Next.js 15 (:3000)
│       └── src/
│           ├── app/            # App Router pages
│           ├── ui/             # Component UI cơ bản dùng chung (Button, Input, Card, Badge...)
│           ├── features/       # Tính năng theo màn hình (create-lecture, outline-review, slide-studio, presenter, video-branch, curricula...)
│           └── lib/            # API client & quản lý theme Sáng/Tối
│
├── infra/
│   ├── vps/                    # Caddyfile HTTPS cho production
│   └── vast/                   # Máy GPU thuê trên Vast.ai: giọng đọc, OCR và lệnh bật tắt
│
├── spec/                       # Tài liệu thiết kế, API contract, task backlog & ADR
├── docker-compose.yml          # Môi trường local dev
├── docker-compose.prod.yml     # Môi trường production trên VPS
├── Makefile                    # Các lệnh tắt thường dùng
└── .env.example                # Mẫu biến môi trường (copy thành .env khi chạy)
```

---

## Biến môi trường & Chế độ Mock

Mặc định [.env.example](.env.example) bật sẵn chế độ giả lập AI để team phát triển và chạy thử **không cần API key hay GPU**:

- `LLM_MOCK_MODE=true` — giả lập soạn dàn ý & nội dung bài giảng
- `IMAGE_GEN_MOCK_MODE=true` — giả lập tạo ảnh minh họa slide
- `TTS_MOCK_MODE=true` — giả lập đọc lời giảng
- `OCR_MOCK_MODE=true` — giả lập quét chữ từ PDF scan / ảnh chụp

Khi chạy thật, đặt `*_MOCK_MODE=false` tương ứng rồi điền `LLM_API_KEY` (OpenRouter, dùng cho cả tạo hình), `VAST_API_KEY` (giọng đọc và OCR, bật máy bằng `make gpu-up`, xem [infra/vast](infra/vast/README.md)). Chi tiết từng biến xem chú thích trong [.env.example](.env.example).

---

## Các lệnh thường dùng

### Docker & Build
```bash
make up          # Tạo .env (nếu thiếu), build và chạy toàn bộ stack local
make up-images   # Như trên nhưng tải image dựng sẵn, không build (thêm IMAGE_TAG=<mã commit> để chọn bản)
make down        # Dừng stack local
make logs        # Theo dõi log api, worker, renderer
make prod-up     # Chạy cấu hình production (docker-compose.prod.yml)
make prod-pull   # Như trên nhưng chỉ build web, phần còn lại tải image dựng sẵn
make prod-down   # Dừng cấu hình production
make smoke-test  # Kiểm tra 5 bước sau deploy (web, /health, packs, đăng nhập, credit)
```

### Kiểm tra code trước khi tạo PR
```bash
make check       # Kiểm tra syntax Python (compileall) + TypeScript (pnpm typecheck); cần chạy pnpm install trước
```

Chạy riêng lint/typecheck:
```bash
pnpm typecheck
cd apps/api && uv run ruff check app
```

### Database & Migration
```bash
# Chạy migration
make migrate

# Tạo migration mới sau khi sửa models.py
cd apps/api && uv run alembic revision --autogenerate -m "mo-ta-ngan-gon"
```

### Quản lý người dùng & Credit (CLI)
```bash
# Tạo user mới
docker compose exec api uv run python -m app.cli create-user -e teacher@school.edu.vn -p MatKhau123! -c 200

# Tạo admin mới
docker compose exec api uv run python -m app.cli create-user -e lead@school.edu.vn -p MatKhau123! --admin

# Cộng (hoặc trừ) credit cho user
docker compose exec api uv run python -m app.cli grant-credits -e teacher@school.edu.vn -a 100 --note "Bonus test"
```

---

## Quy ước code trong team

- **Backend (`apps/api`)**: Python 3.12+, quản lý gói bằng `uv`. Code nghiệp vụ đặt theo module trong `app/domains/<module>/` (`models.py`, `schemas.py`, logic xử lý, `router.py`). Mọi bảng dùng khóa chính `UUID v4` và timestamp chuẩn `UTC` (`TIMESTAMPTZ`).
- **Frontend & Video (`apps/web`, `apps/renderer`, `packages/design-system`)**: TypeScript bật `strict: true`, quản lý bằng `pnpm workspaces`.
- **Single source of truth cho theme slide**: Mọi màu sắc 4 giao diện slide nằm ở [packages/design-system/src/tokens/themes.json](packages/design-system/src/tokens/themes.json) — cả TypeScript và Python ([apps/api/app/media/slide_spec.py](apps/api/app/media/slide_spec.py)) đều đọc chung file này.
- **Biến môi trường**: Không commit `.env` hay file chứa secret. Khi thêm biến môi trường mới, luôn cập nhật [.env.example](.env.example) kèm chú thích ngắn gọn.
- **Lockfiles**: Luôn commit `pnpm-lock.yaml` và `uv.lock` khi thay đổi dependency để cả team build giống nhau.

---

## Xử lý sự cố thường gặp

- **Xung đột cổng (`3000`, `4000`, `5432`, `6379`, `8000`, `9000`, `9001`)**: Kiểm tra tiến trình đang chiếm cổng trên máy hoặc tạm tắt service local (PostgreSQL/Redis cài sẵn trên host) trước khi chạy `make up`.
- **Container `api` khởi động lại liên tục lần đầu**: Chờ `postgres` healthy xong rồi chạy lại `docker compose logs -f api` để xem lỗi migration (nếu có).
- **Reset sạch DB local khi schema thay đổi lớn**: `docker compose down -v && make up` *(lưu ý: lệnh này xóa toàn bộ dữ liệu trong volume Docker local)*.
- **Web không gọi được API**: Kiểm tra `NEXT_PUBLIC_API_URL` trong `.env` và `CORS_ORIGINS` khớp với URL trình duyệt đang mở (`http://localhost:3000`).

---

## Tài liệu kỹ thuật (`spec/`)

Khi mới vào team hoặc cần tra cứu sâu trước khi làm task, hãy bắt đầu từ [spec/README.md](spec/README.md):

- [11-user-flow.md](spec/11-user-flow.md) — **Đọc đầu tiên**: luồng sử dụng của giáo viên (thiết kế mục tiêu, đang chuyển đổi)
- [01-architecture-overview.md](spec/01-architecture-overview.md) — Kiến trúc tổng thể & luồng giao tiếp giữa các service
- [02-database-and-billing.md](spec/02-database-and-billing.md) — Schema PostgreSQL (`pgvector`), khóa dòng chống trừ nhầm & hoàn credit
- [03-design-system-and-ui.md](spec/03-design-system-and-ui.md) — Giao diện Sáng/Tối & khung `<SlideCanvas />` dùng chung giữa Web và Remotion
- [04-subject-design-and-element-library.md](spec/04-subject-design-and-element-library.md) — Design System 3 tầng theo môn học, bộ Element mẫu & Kho Visual Element AI tái sử dụng
- [05-document-and-lecture-pipeline.md](spec/05-document-and-lecture-pipeline.md) — Đọc tài liệu dài, Hybrid OCR, gói môn học & kiểm tra chéo chống bịa nguồn
- [06-api-and-realtime-events.md](spec/06-api-and-realtime-events.md) — Danh sách REST endpoint và sự kiện thời gian thực (SSE)
- [07-technical-challenges-and-solutions.md](spec/07-technical-challenges-and-solutions.md) — Giải pháp thực chiến cho 7 bài toán kỹ thuật khó của dự án
- [08-local-dev-and-deployment.md](spec/08-local-dev-and-deployment.md) — Cẩm nang sửa code nhanh & hướng dẫn deploy VPS + R2 + Vast.ai
- [09-glossary.md](spec/09-glossary.md) — Bảng thuật ngữ dự án (nghiệp vụ ↔ tên class/bảng trong code)
- [10-implementation-tasks.md](spec/10-implementation-tasks.md) — Backlog 83 thẻ Trello (1 thẻ = 1 Pull Request nhỏ) & kế hoạch 6 Sprint
- [spec/decisions/](spec/decisions/) — Các ghi chú quyết định kiến trúc (ADR `001`..`006`)
