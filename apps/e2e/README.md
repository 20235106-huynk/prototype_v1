# Thử cả hệ thống bằng trình duyệt

Một trình duyệt thật đi hết việc của giáo viên: tải tài liệu, duyệt dàn ý, sửa slide và hình, trình chiếu, tải PowerPoint, làm video, gửi link cho học sinh, xóa bài. Mọi model AI chạy giả lập nên không tốn tiền.

- Chạy tự động trên GitHub Actions (`.github/workflows/browser-test.yml`). Ảnh từng bước, báo cáo, log và mức RAM nằm trong mục **Artifacts** của lần chạy.
- Không chạy trên máy cá nhân vì phải build cả hệ thống. Nếu hệ thống đã chạy sẵn ở nơi khác:

  ```bash
  cd apps/e2e
  pnpm install --frozen-lockfile --ignore-workspace
  E2E_WEB_URL=http://localhost:3000 pnpm test:browser
  ```

- `gallery/` chụp từng kiểu slide mẫu bằng đúng `SlideCanvas`, để xem bằng mắt và bắt lỗi tràn khung mà không cần dựng hệ thống. Ảnh nằm trong artifact `slide-gallery`. `pnpm test:markup` chỉ cần Node; `pnpm test:gallery` cần Chrome.
- Cần Google Chrome. Phần kiểm tra file đã xóa gọi `docker compose exec minio`, nên phải chạy trên máy đang có các container.
- Bài thử tạo và xóa bài giảng bằng tài khoản admin mặc định trong `.env.example`. Không trỏ vào hệ thống thật.
