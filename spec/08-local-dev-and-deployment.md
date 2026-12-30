# 08. Phát Triển Trên Máy Local, Cẩm Nang Sửa Code & Triển Khai Server

## 1. Chạy dự án khi phát triển

### 1.1. Chạy toàn bộ bằng Docker (Nhanh nhất để test cả luồng)
```bash
cp .env.example .env
make up
```

Lệnh này dựng sẵn PostgreSQL (`pgvector`), Redis, MinIO (tạo sẵn bucket công khai `lecture-assets` và bucket riêng tư `lecture-private`), FastAPI, ARQ Worker, dịch vụ Remotion và giao diện Next.js.

Không muốn build trên máy thì tải image GitHub Actions đã dựng:
```bash
make up-images                               # bản mới nhất của main
make up-images IMAGE_TAG=<mã commit đầy đủ>  # một commit cụ thể, kể cả commit của PR đang mở
```
Cách này chạy mã nằm trong image nên sửa code trên máy không có tác dụng.

### 1.2. Chạy từng phần trực tiếp trên máy để code cho nhanh
Bạn có thể chỉ bật Postgres + Redis + MinIO bằng Docker (`docker compose up -d postgres redis minio minio-init`), sau đó mở các tab terminal chạy:
- `make dev-api` — chạy FastAPI có tự động reload khi lưu file Python.
- `make dev-worker` — chạy tiến trình xử lý job nền, tự chạy lại khi sửa code.
- `make dev-renderer` — chạy dịch vụ xuất video Remotion ở cổng `:4000`.
- `make dev-web` — chạy giao diện Next.js ở cổng `:3000`.
- Đặt breakpoint: chọn **API**, **Worker** hoặc **Web (Chrome)** trong mục Run and Debug của VS Code ([launch.json](../.vscode/launch.json)).
- Vẽ hình khoa học cần [Tectonic](https://github.com/tectonic-typesetting/tectonic/releases) 0.17.0: khai `TECTONIC_BIN`, `TECTONIC_CACHE_DIR` trong `.env`, rồi chạy một lần `cd apps/api && uv run python -m app.media.figures.samples` (cần mạng) để nạp gói LaTeX. Không cài thì các test vẽ được bỏ qua.
- `make check` — kiểm tra nhanh cú pháp toàn bộ file Python và kiểu TypeScript trước khi commit (chạy `pnpm install` một lần trước đó).

---

## 2. Cẩm nang sửa code nhanh ("Muốn làm X thì mở file nào?")

| Việc bạn muốn làm | File cần mở |
| :--- | :--- |
| **Thêm một môn học mặc định cho toàn hệ thống** | Người dùng cuối có thể tự tạo trực tiếp trên Web qua nút **+ Tạo môn mới bằng AI** ([PackBuilderModal.tsx](../apps/web/src/features/subject-packs/PackBuilderModal.tsx) → [pack_assistant.py](../apps/api/app/domains/lectures/pack_assistant.py)); hoặc nếu muốn đóng cứng thành gói mặc định trong code thì thêm vào `BUILTIN_SUBJECT_PACKS` tại [domains/lectures/packs.py](../apps/api/app/domains/lectures/packs.py). |
| **Đổi tiêu chuẩn đầu vào, đầu ra hoặc khung tiết của một môn** | Sửa dữ liệu, không sửa code: `standards/defaults.json` cho mặc định, hoặc bản riêng của giáo viên trên web (`PR-FLOW-13`). |
| **Thêm chương trình dạy của một môn, một lớp** | Không sửa code: người dùng nạp ở mục **Chương trình của tôi** (`PR-FLOW-12`). |
| **Thêm hoặc chỉnh màu một giao diện Slide** | Sửa bảng màu tại [themes.json](../packages/design-system/src/tokens/themes.json) và thêm tên theme vào kiểu `SlideThemeName` ở [types/slide.ts](../packages/design-system/src/types/slide.ts) cùng [media/slide_spec.py](../apps/api/app/media/slide_spec.py). |
| **Sửa bố cục hiển thị của một tờ Slide 16:9** | Sửa component [SlideCanvas.tsx](../packages/design-system/src/components/SlideCanvas.tsx) — thay đổi sẽ áp dụng cho cả khung xem trước trên Web lẫn video MP4 của Remotion. (Nếu muốn bản HTML5 độc lập cũng giống vậy thì cập nhật thêm template trong [media/slide_renderer.py](../apps/api/app/media/slide_renderer.py)). |
| **Thêm khối thành phần chuyên môn (`SlideElement`) cho môn học** | Xem thiết kế tại [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md): khai báo kiểu trong [types/elements.ts](../packages/design-system/src/types/elements.ts) & [media/slide_spec.py](../apps/api/app/media/slide_spec.py), dựng component React trong `packages/design-system/src/components/` và gắn vào `preferred_elements` của [domains/lectures/packs.py](../apps/api/app/domains/lectures/packs.py). |
| **Đổi màu sắc chế độ Sáng / Tối của trang Web** | Sửa các biến `--ds-*` trong [ui-tokens.css](../packages/design-system/src/tokens/ui-tokens.css). |
| **Điều chỉnh prompt lên dàn ý hoặc chấm điểm kiểm tra chéo** | Sửa trong [domains/lectures/composer.py](../apps/api/app/domains/lectures/composer.py). |
| **Hiểu hoặc đổi luồng sử dụng của giáo viên** | Bắt đầu từ [11-user-flow.md](11-user-flow.md), sửa tài liệu trước rồi mới sửa code. |
| **Đổi mức phí Credit** | Sửa biến `COST_*` trong `.env` (mặc định ở [core/config.py](../apps/api/app/core/config.py)). Web không tự tính tiền mà hỏi `GET /lectures/{id}/estimate`. |
| **Viết phần xử lý của một lần chạy AI** | Mỗi loại một file trong [workers/runs/](../apps/api/app/workers/runs/); trừ và hoàn tiền ở [lectures/runs.py](../apps/api/app/domains/lectures/runs.py). |
| **Thêm cột mới vào bảng Database** | Sửa `models.py` trong `apps/api/app/domains/<tên-mảng>/` (đảm bảo đã được export qua `app/domains/__init__.py`), sau đó chạy:<br>`cd apps/api && uv run alembic revision --autogenerate -m "mo_ta" && uv run alembic upgrade head` |

---

## 3. Các bước đưa lên Server thật (VPS + Cloudflare R2 + Runpod)

### Bước 1: Tạo kho chứa file trên Cloudflare R2
1. Tạo bucket `lecture-assets` trên Cloudflare R2.
2. Nối một tên miền phụ công khai vào bucket (ví dụ `https://assets.tenmien.com`) và mở quyền CORS cho `https://tenmien.com`.
3. Tạo thêm bucket **riêng tư** `lecture-private` cho video và tài liệu gốc. Không nối tên miền công khai và không bật `r2.dev` cho bucket này: video được phát qua URL có hạn ký trên địa chỉ S3 của R2 (R2 không nhận URL ký trên tên miền riêng). Tắt link chia sẻ thì học sinh không xin được URL mới; URL đã cấp còn mở được tới khi hết `SIGNED_URL_EXPIRE_SECONDS` (mặc định 3 giờ). Mở CORS `GET` cho `https://tenmien.com` để nút **Tải video** chạy được.
4. Tạo cặp khóa R2 S3 API Token có quyền Đọc & Ghi trên cả hai bucket. Ứng dụng không tự tạo bucket; hai tên bucket trùng nhau thì API và worker báo lỗi và không khởi động.

### Bước 2: Tạo 3 Endpoint GPU trên Runpod Serverless
Làm theo hướng dẫn từng lệnh trong [infra/runpod/README.md](../infra/runpod/README.md):
1. **LLM + Vision OCR**: Dùng template vLLM chạy model `Qwen/Qwen4-35B-A3B-FP8` (`workers_min=0`, bật FlashBoot).
2. **Tạo ảnh**: Build & đẩy image từ `infra/runpod/image_worker` (`FLUX.2-klein-4B`, `workers_min=0`).
3. **Đọc giọng TTS**: Build & đẩy image từ `infra/runpod/tts_worker` (`VieNeu-TTS-v3-Turbo`, `workers_min=0`).

### Bước 3: Dựng ứng dụng trên CPU VPS (Ubuntu 24.04, tối thiểu 4 vCPU / 8 GB RAM)
1. Trỏ DNS bản ghi `A` của `tenmien.com` về địa chỉ IP của VPS.
2. Cài Docker & Docker Compose, kéo mã nguồn về và tạo file `.env` từ `.env.example`:
   - Đặt `APP_ENV="production"`, `DEBUG=false`, `APP_DOMAIN="tenmien.com"`, `NEXT_PUBLIC_API_URL="https://tenmien.com"`, `CORS_ORIGINS='["https://tenmien.com"]'`.
   - Đổi toàn bộ mật khẩu và khóa bí mật (`SECRET_KEY`, `ADMIN_SESSION_SECRET_KEY`, `POSTGRES_PASSWORD`, `FIRST_ADMIN_PASSWORD`, `REMOTION_API_TOKEN`). Tạo mỗi giá trị bằng một lần chạy `openssl rand -hex 32`. Trừ `POSTGRES_PASSWORD`, các biến này còn để mặc định hoặc quá ngắn (khóa dưới 32 ký tự, mật khẩu admin dưới 15 ký tự) thì API và worker không khởi động; log ghi tên biến cần sửa, không ghi giá trị.
   - Server đã chạy từ trước: thêm `ADMIN_SESSION_SECRET_KEY` trước khi nâng cấp. Đổi `SECRET_KEY` thì mọi người phải đăng nhập lại. Đổi `FIRST_ADMIN_PASSWORD` **không** đổi mật khẩu của tài khoản admin đã tạo; nếu tài khoản đó còn dùng mật khẩu mặc định thì phải đổi trong trang `/admin`, mục Users.
   - Điền thông tin Cloudflare R2 (`S3_ENDPOINT_URL`, `S3_PUBLIC_URL="https://assets.tenmien.com"`, `S3_PUBLIC_URL_INCLUDE_BUCKET=false`, `S3_PRIVATE_BUCKET_NAME="lecture-private"`; để trống `S3_PUBLIC_ENDPOINT_URL`).
   - Điền `RUNPOD_API_KEY`, đường dẫn 3 endpoint Runpod và đổi cả 4 cờ `*_MOCK_MODE=false`.
   - Đặt `IMAGE_GEN_ENABLED=false` cho tới khi đã nghiệm thu worker hình trên GPU (khi đó có thể giữ `IMAGE_GEN_MOCK_MODE=true` và bỏ qua `IMAGE_GEN_BASE_URL`).
3. Chạy lệnh khởi động (Caddy sẽ tự động lấy chứng chỉ HTTPS miễn phí):
   ```bash
   make prod-up
   ```
   VPS yếu thì dùng `make prod-pull`: chỉ build web, còn API, worker và renderer tải image dựng sẵn (`IMAGE_TAG` như mục 1.1).
4. **Giới hạn RAM & Kiểm tra trạng thái container**:
   - `docker-compose.prod.yml` đặt `mem_limit` cho từng container ứng dụng: `renderer` `3000m`, `api` `1536m`, `worker` `1536m`, `web` `512m` (`api` và `worker` chạy tiến trình con đọc file nên cần trần RAM đủ cho file nặng).
   - Xem trạng thái healthcheck của các container:
     ```bash
     docker compose -f docker-compose.prod.yml ps
     docker stats
     ```
     Lưu ý: Docker Compose chỉ đánh dấu `unhealthy` ở cột trạng thái chứ không tự khởi động lại container `unhealthy`.
   - Kiểm tra nhanh API cùng kết nối PostgreSQL và Redis (trả `200` khi cả hai thông, `503` khi một phần lỗi):
     ```bash
     curl -i https://tenmien.com/health
     ```
   - Hoặc chạy kiểm tra toàn bộ 5 bước sau deploy (web, `/health`, danh sách gói môn, đăng nhập, credit). Nên tạo một tài khoản riêng chỉ để kiểm tra, không dùng tài khoản admin; nhập mật khẩu bằng `read -rs` để tránh lưu vào lịch sử shell:
     ```bash
     read -rs -p "Mật khẩu smoke test: " SMOKE_PASSWORD; echo
     SMOKE_WEB_URL=https://tenmien.com \
     SMOKE_API_URL=https://tenmien.com \
     SMOKE_EMAIL=smoke@tenmien.com \
     SMOKE_PASSWORD="$SMOKE_PASSWORD" \
     make smoke-test
     ```

### Bước 4: Việc phải làm khi đưa link chia sẻ video và chức năng xóa bài lên
- [ ] **Chuyển và xóa file cũ ở bucket công khai**, nếu server đã có dữ liệu từ trước khi có bucket riêng tư. Trước khi chạy code mới, chép `lectures/*/videos/`, `lectures/*/visuals/`, `lectures/*/audio/`, `curricula/` và toàn bộ `materials/` (kể cả `materials/*/*/images/`) sang `lecture-private` với đúng khóa cũ; mở thử vài file rồi mới xóa bản ở `lecture-assets`. Chưa chuyển thì video, hình, lời đọc và tài liệu cũ không mở được; chưa xóa thì ai có URL cũ vẫn xem được.
- [ ] **Mở thử một link chia sẻ trên Safari iOS và Chrome Android** trước khi bật cho người dùng: trang `/s/{token}` đã có nhưng chưa được thử trên điện thoại thật.
- [ ] **Thử xóa một file trên bucket thử**, cả R2 lẫn MinIO: tải lên `thu/xoa/a.txt` rồi gọi `delete_prefix("thu/xoa/")` ([core/storage.py](../apps/api/app/core/storage.py)) và xem file đã mất chưa. botocore gửi `DeleteObjects` kèm mã kiểm tra CRC32, chưa xác nhận được hai kho này có chấp nhận không. Nếu bị từ chối thì bài vẫn xóa được nhưng file còn nằm lại, và log ghi `Could not delete files under ...`.

---

## 4. Những lưu ý an toàn trước khi mở cho người dùng thật

- Mở tường lửa trên VPS chỉ cho phép các cổng `22` (SSH), `80` và `443`. Các cổng nội bộ `5432` (Postgres), `6379` (Redis) và `4000` (Remotion) đã được khóa không mở ra ngoài trong `docker-compose.prod.yml`.
- Giữ `ALLOW_PUBLIC_REGISTRATION=false` chừng nào bạn chưa gắn cổng thanh toán để tránh bị bot đăng ký chạy tốn hạn mức GPU.
- Đặt giới hạn `workers_max` vừa phải trên Runpod (ví dụ `2` hoặc `3` worker mỗi endpoint) để kiểm soát trần chi phí theo giờ cao điểm.
- Cài lịch sao lưu PostgreSQL mỗi ngày theo mục 5.

### Mẫu CORS cho bucket Cloudflare R2

Dán vào **R2 → chọn bucket → Settings → CORS Policy**, làm cho cả `lecture-assets` và `lecture-private`. Đổi `https://tenmien.com` thành tên miền thật, không có dấu `/` ở cuối.

```json
[
  {
    "AllowedOrigins": ["https://tenmien.com"],
    "AllowedMethods": ["GET", "HEAD"],
    "AllowedHeaders": ["Range"],
    "ExposeHeaders": ["Content-Length", "Content-Range", "Accept-Ranges", "ETag"],
    "MaxAgeSeconds": 3600
  }
]
```

`Range` cho phép trình phát video xin từng đoạn của file khi tua.

---

## 5. Sao lưu & phục hồi PostgreSQL

### Sao lưu mỗi ngày
1. Tạo bucket **riêng tư** `lecture-backups` trên R2, không nối tên miền công khai. Cấp cho khóa R2 trong `.env` quyền Đọc & Ghi trên bucket này.
2. Chạy thử trên VPS: `make backup-db`. File nằm ở `backups/postgres/lecture_db_YYYYMMDD_HHMMSS.dump` (giờ UTC). Bản cũ hơn `BACKUP_RETENTION_DAYS` (mặc định 14 ngày) tự bị xóa.
3. Chạy `crontab -e` và thêm dòng sau để sao lưu lúc 3 giờ sáng theo giờ VPS (đổi `/opt/prototype_v1` thành thư mục mã nguồn):
   ```cron
   0 3 * * * cd /opt/prototype_v1 && bash infra/vps/backup-db.sh >> "$HOME/backup-db.log" 2>&1
   ```

Bản sao lưu chỉ gồm database, không gồm ảnh và video trên R2. Cất riêng một bản `.env` ở nơi an toàn, vì file này không nằm trong bản sao lưu.

### Phục hồi
Chạy trong thư mục mã nguồn trên VPS. Nếu là VPS mới, tạo lại `.env` trước. Các lệnh dùng tên mặc định `lecture_user` và `lecture_db`.

1. Tải file `.dump` cần dùng từ trang R2 về thư mục mã nguồn và đổi tên thành `restore.dump`.
2. Dừng ứng dụng, chỉ chạy Postgres:
   ```bash
   docker compose -f docker-compose.prod.yml stop api worker
   docker compose -f docker-compose.prod.yml up -d --wait postgres
   ```
3. Nạp vào một database mới, chưa đụng tới database cũ:
   ```bash
   docker compose -f docker-compose.prod.yml exec -T postgres createdb -U lecture_user lecture_restore
   docker compose -f docker-compose.prod.yml exec -T postgres pg_restore -U lecture_user -d lecture_restore --exit-on-error < restore.dump
   ```
4. Kiểm tra dữ liệu, ví dụ đếm số tài khoản:
   ```bash
   docker compose -f docker-compose.prod.yml exec -T postgres psql -U lecture_user -d lecture_restore -c "SELECT count(*) FROM users"
   ```
5. Đổi tên để dùng database vừa phục hồi, rồi chạy lại ứng dụng:
   ```bash
   docker compose -f docker-compose.prod.yml exec -T postgres psql -U lecture_user -d postgres -v ON_ERROR_STOP=1 \
     -c "ALTER DATABASE lecture_db RENAME TO lecture_db_old" \
     -c "ALTER DATABASE lecture_restore RENAME TO lecture_db"
   make prod-up
   ```
6. Khi ứng dụng đã chạy ổn, xóa database cũ và file tải về:
   ```bash
   docker compose -f docker-compose.prod.yml exec -T postgres dropdb -U lecture_user lecture_db_old
   rm restore.dump
   ```

---

## 6. Lộ trình công việc tiếp theo

Toàn bộ danh sách công việc mở rộng (luồng sử dụng theo từng bước, kiểm thử tự động, xuất `.pptx`, OCR chạy nền, tích hợp TTS/FLUX thật trên Runpod, Design System theo môn học và Kho Visual Element tái sử dụng) được quản lý tập trung và chia nhỏ theo từng thẻ 1–2.5 giờ tại **[10-implementation-tasks.md](10-implementation-tasks.md)**.
