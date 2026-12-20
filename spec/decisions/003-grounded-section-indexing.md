# Quyết định 003: Đánh mã mục lục `sec_XX` và kiểm tra chéo với tài liệu gốc

## Vấn đề gặp phải
Nếu nhét thẳng văn bản tài liệu vào một prompt duy nhất rồi cắt bớt phần đuôi khi quá dài, bài giảng sinh ra luôn bị thiếu các chương cuối. Ngược lại, nếu chỉ cắt nhỏ văn bản bỏ vào Vector DB (RAG truyền thống), AI mất cái nhìn tổng thể về thứ tự trước-sau của giáo trình và vẫn hay tự chêm thêm ví dụ, số liệu bên ngoài.

## Lựa chọn của dự án
1. Khi đọc tài liệu, hệ thống tách văn bản theo tiêu đề thành các mục có thứ tự `sec_01`, `sec_02`... kèm vị trí trang gốc và bản tóm tắt 2 câu lưu vào bảng `material_sections` (có hỗ trợ thêm cột vector `pgvector`).
2. Bước lên dàn ý đọc trọn **Mục lục tóm tắt** từ `sec_01` đến mục cuối cùng để chia chương hợp lý và chỉ định rõ chương nào lấy từ những `sec_XX` nào.
3. Bước soạn slide chỉ nạp nguyên văn đúng các `sec_XX` được giao, ghi nhận vị trí trang xuống chân mỗi slide, sau đó chạy thêm một bước kiểm tra chéo ở `temperature=0.0` để gạt bỏ mọi chi tiết không xuất hiện trong văn bản nguồn.
