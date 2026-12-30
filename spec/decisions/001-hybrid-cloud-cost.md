# Quyết định 001: Kết hợp CPU VPS + Cloudflare R2 + Runpod Serverless GPU

> Từ 30/12/2026 LLM và tạo hình gọi API ([009](009-hosted-llm-and-image-api.md)); giọng đọc và OCR chạy trên Vast.ai ([011](011-gpu-workers-on-vast.md)).

## Vấn đề gặp phải
Ứng dụng web, API và trang xem bài giảng cần hoạt động liên tục 24/7, trong khi việc chạy model LLM 35B, tạo ảnh FLUX.1 và đọc giọng TTS lại cần card GPU lớn (24–48 GB VRAM). Nếu thuê máy chủ GPU bật 24/7 thì chi phí hàng tháng rất cao dù ban đêm hoặc ngoài giờ soạn bài gần như không có ai tạo video. Ngoài ra, file video MP4 nếu phát trực tiếp từ AWS S3 sẽ tốn phí băng thông mỗi lần học sinh mở xem lại.

## Lựa chọn của dự án
1. Đặt toàn bộ phần web, database PostgreSQL, hàng đợi Redis và dịch vụ ghép video trên một **CPU VPS** phổ thông (chi phí cố định thấp).
2. Đưa cả 3 tác vụ AI sang **Runpod Serverless GPU** với cấu hình `workers_min = 0` để tự tắt về $0 khi không có yêu cầu. Với tạo ảnh và TTS, worker gọi `/run` rồi hỏi `/status` định kỳ thay vì chờ `/runsync` để không bị đứt kết nối khi GPU mất 30–60 giây khởi động nguội.
3. Lưu toàn bộ tài liệu gốc, ảnh slide và video MP4 trên **Cloudflare R2** để hưởng chính sách miễn phí hoàn toàn băng thông tải ra ($0 egress).
4. Mọi service gọi AI đều có chế độ giả lập (`*_MOCK_MODE=true`) để lập trình viên code và test hết luồng trên laptop thường.
