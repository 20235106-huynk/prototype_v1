# Quyết định 008: Core có cổng, gói môn là module cắm vào

Ngày chốt: 30/12/2026.

## Vấn đề gặp phải
Phần riêng của từng môn nằm lẫn trong core: 7 gói viết cứng trong `packs.py`, 19 khối slide trong một union, luật kiểm tra trong `composer.py`. Thêm một môn là sửa nhiều file của core. Gói cũ cũng chỉ là dữ liệu cho AI, trong khi mỗi môn cần loại tiết, tùy chọn, công cụ và bước kiểm tra khác nhau.

## Lựa chọn của dự án
| Tầng | Ở đâu | Chứa gì |
| :--- | :--- | :--- |
| Core | `apps/*`, `packages/design-system` | Đọc tài liệu, chạy AI, credit, 4 trang, khung slide, lời đọc, video, PowerPoint. Không biết tên môn nào |
| Thư viện chung | `packages/subject-packs/lecture_packs/shared` (và `kit` khi có thêm khối/hình chung) | Hàm kiểm tra, khối và hình nhiều môn dùng lại (ví dụ đối chiếu trích dẫn nguyên văn ở `shared/quotes.py`) |
| Gói môn | `packages/subject-packs/lecture_packs/<môn>` | Bản khai, code Python và giao diện riêng của môn (đã có `math` và `literature`) |

### Luật kết nối
1. Core định nghĩa cổng ở `app/ports/` (Python) và `packages/design-system/src/ports/` (TypeScript). Trong core, chỉ `app/ports/registry.py` và điểm khởi động của web, renderer được import gói môn.
2. Phía Python, gói môn chỉ import `app.ports`, `app.media.slide_spec` và `app.media.element_outline`. Các gói không import nhau; đồ dùng chung nằm ở `shared` (và `kit`).
3. Cổng trống, gói lỗi hoặc quá giờ thì core chạy như không có gói. Bài vẫn xong, credit không đổi.
4. Gói không nhận phiên database, credit, tự lưu hay Hoàn tác. Nó nhận bản chép dữ liệu và trả kết quả.
5. Gói chỉ báo chỗ cần xem lại, không tự sửa nội dung.
6. Bản khai ghi `ports_version`. Không khớp thì máy chủ báo lỗi lúc khởi động.

### Các cổng
| Nhóm | Cổng |
| :--- | :--- |
| Quy trình | `before_outline`, `after_outline`, `chapter_prompt`, `after_chapter`, `after_deck`, `narration_prompt`, `after_narration` |
| Nội dung slide | `BlockModule`: phần Python (kiểm tra dữ liệu, dàn chữ cho PowerPoint, mẫu cho AI) và phần TypeScript (vẽ, sửa) cùng một `type` |
| Cách dạy | `teaching` trong bản khai: năng lực, quy tắc soạn, tiêu chí đối chiếu, khối và hình được dùng. Có mục này thì gói hiện trong danh sách môn |
| Giao diện | Loại tiết và tùy chọn là dữ liệu trong bản khai, core tự vẽ. Khối và công cụ sửa là component |

Viết lại một slide cũng đi qua `chapter_prompt` và `after_chapter`. Dịch vụ ngoài (LLM, giọng đọc, tạo hình, kho file...) vẫn chọn bằng biến môi trường như cũ.

### Bài cũ
- 7 gói cũ và 19 khối cũ giữ nguyên chỗ, chuyển dần khi làm tới môn dùng chúng.
- Bài lưu `pack_version`. Nhóm sửa gói thì bài cũ không đổi và không bị báo cũ; bản mới chỉ dùng khi tạo lại.
- Khối của gói đã bị rút được giữ nguyên dữ liệu và hiện dạng chữ.

### Gói của người ngoài (chưa làm)
Dùng cùng bản khai, chỉ chọn khối và bước kiểm tra đã đăng ký, không chứa code. Chỉ người tạo dùng được; bản đưa ra cộng đồng phải được nhóm duyệt.

## Cách đã cân nhắc nhưng không chọn
- **Gói chỉ là file JSON**: không chứa được công cụ và bước kiểm tra riêng.
- **Mỗi môn một package Python và một package npm**: 24 file cấu hình cho 12 môn, trong khi mọi gói phát hành cùng nhau.
- **Khối nằm trong gói môn, chỉ tải khi mở môn đó**: đổi môn thì slide cũ không vẽ được, KHTN không dùng được hình của Lí và Hóa. Toàn bộ khối hiện có cũng chỉ khoảng 100 KB mã nguồn.
- **Chạy code của người ngoài trong môi trường cách ly**: quá nặng để vận hành và kiểm duyệt.

## Đánh đổi
- Hàm của gói chạy đồng bộ trong luồng riêng. Quá giờ thì core bỏ kết quả nhưng không dừng được luồng đó, nên gói không được lặp vô hạn hay gọi mạng.
- Kiểu của khối phải khai ở cả Python và TypeScript. Test chung của gói so hai bên.
