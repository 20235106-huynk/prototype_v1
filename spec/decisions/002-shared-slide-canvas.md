# Quyết định 002: Dùng chung một component `<SlideCanvas />` cho cả Web và Remotion

## Vấn đề gặp phải
Ở phiên bản đầu, giao diện tờ slide được viết lặp lại ở nhiều nơi: dịch vụ Remotion viết một kiểu bằng React, trang web viết một form chỉnh sửa chữ thuần túy không có hình xem trước, còn Python lại tự định nghĩa danh sách bảng màu riêng. Hậu quả là giáo viên khi sửa chữ không biết slide thực tế trông thế nào cho đến khi bấm chờ server xuất lại video, và mỗi lần thêm bố cục mới (như công thức toán hay hộp code) rất dễ bị sót giữa các bên.

## Lựa chọn của dự án
1. Gom bảng màu (`themes.json`), kiểu dữ liệu TypeScript và component React `<SlideCanvas />` vào gói nội bộ **`packages/design-system`**.
2. Trên trình duyệt (`apps/web`), màn hình sửa slide nhúng trực tiếp `<SlideCanvas />` thu phóng theo khung 16:9 nên giáo viên gõ tới đâu thấy ngay tờ slide thật tới đó.
3. Dưới máy chủ xuất video (`apps/renderer`), Remotion dùng lại chính `<SlideCanvas />` đó, chỉ truyền thêm tham số chuyển động theo từng frame, phụ đề và file âm thanh để xuất ra MP4.
4. Phía Python (`apps/api/app/media/slide_spec.py`) cũng đọc chung file `themes.json` để dữ liệu màu sắc luôn đồng nhất từ đầu đến cuối.
