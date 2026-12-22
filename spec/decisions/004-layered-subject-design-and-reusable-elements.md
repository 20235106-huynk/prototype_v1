# Quyết định 004: Design System 3 tầng theo môn học & Kho Visual Element AI tái sử dụng

## Vấn đề gặp phải
1. Mỗi môn học có cấu trúc sư phạm rất khác nhau (Toán–Lý cần khung định lý, bảng giải nghĩa đại lượng và biến đổi từng bước; CNTT cần tô sáng dòng code và sơ đồ luồng; Ngoại ngữ cần thẻ từ vựng IPA, công thức câu và bong bóng hội thoại). Nếu chỉ dùng 8 bố cục gạch đầu dòng chung, slide giữa các môn nhìn đơn điệu và chưa sát thói quen giảng dạy.
2. Ngược lại, nếu tách mỗi môn thành một Design System độc lập hoàn toàn thì rất dễ vỡ cam kết khớp 100% giữa khung xem trước Web và video Remotion (Quyết định 002), đồng thời các môn do giáo viên tự tạo (`CustomSubjectPack`) sẽ không thừa hưởng được.
3. Ở khâu hình ảnh, nếu mỗi bài giảng đều gọi GPU `FLUX.1-schnell` vẽ lại từ đầu các khái niệm quen thuộc (như *cấu tạo tế bào*, *lăng kính quang học*, *nhân vật hội thoại*) thì vừa tốn tiền thuê GPU lặp lại, vừa gặp vấn đề ảnh nền đặc không tiệp màu khi giáo viên đổi nền slide giữa Sáng và Tối.

## Lựa chọn của dự án
1. **Kiến trúc Design System 3 tầng thay vì tách rời từng môn**:
   - **Tầng 1 (Core cố định)**: Giữ nguyên 1 khung `<SlideCanvas />` chuẩn `1920×1080`, vùng an toàn phụ đề và thang chữ dùng chung cho mọi môn.
   - **Tầng 2 (Subject Visual & Motion Preset)**: Mỗi môn có họa tiết nền mờ, nhịp chuyển động Remotion và hậu tố khóa phong cách vẽ ảnh (`visual_style_prompt`), nhưng vẫn cho phép giáo viên đổi qua lại bảng màu Sáng/Tối tùy phòng học.
   - **Tầng 3 (Thư viện `SlideElement` lắp ghép được)**: Chuẩn hóa các khối chuyên môn (`theorem_box`, `formula_legend`, `code_spotlight`, `flow_diagram`, `vocab_card`, `dialogue_bubbles`, `timeline_strip`...) trong `packages/design-system`. Cả môn mặc định lẫn môn tự tạo (`CustomSubjectPack`) đều chọn ghép từ thư viện này qua `preferred_elements`.
2. **Phân vai rõ giữa Code và Model Sinh Ảnh**:
   - Mọi thành phần có chữ tiếng Việt, công thức toán và sơ đồ khối có nhãn đều dựng bằng **React / SVG / KaTeX** để không bao giờ bị lỗi chữ do AI vẽ sai.
   - Model `FLUX.1-schnell` chuyên sinh **visual element không chứa chữ (`text-free`)** và chạy kèm bước tách nền **PNG trong suốt (`RGBA`)** ngay trên Runpod worker đối với sticker/nhân vật để đặt đẹp trên mọi màu nền slide.
3. **Cơ chế "Tìm trước — Sinh sau — Lưu tái sử dụng" với `pgvector`**:
   - Lưu mọi element hình ảnh sinh ra vào bảng `visual_elements` (kèm vector ngữ nghĩa `Vector(1024)` và file PNG trên Cloudflare R2/MinIO).
   - Khi soạn bài mới, hệ thống tìm trong `visual_elements` trước; chỉ khi chưa có hình tương đồng đạt ngưỡng mới gọi Runpod GPU sinh mới và lưu lại cho các bài giảng sau dùng chung.

> **Điều chỉnh bởi [Quyết định 005](005-stepwise-lecture-flow.md)**: khi kho không có hình phù hợp, hệ thống để khung chờ thay vì tự sinh. Hình mới chỉ được tạo khi giáo viên bấm.
