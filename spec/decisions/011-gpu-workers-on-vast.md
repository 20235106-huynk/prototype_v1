# Quyết định 011: Chạy giọng đọc và đọc chữ trên Vast.ai thay cho Runpod

Ngày chốt: 30/12/2026. Thay nơi chạy GPU trong [001](001-hybrid-cloud-cost.md), [007](007-ai-model-choices.md) và [010](010-paddleocr-vl-for-ocr.md). Model giữ nguyên.

## Vấn đề gặp phải
Hai lần gọi thử endpoint Runpod ngày 30/12/2026 đều không có kết quả:
- Lần một chờ 8 phút, worker giọng đọc bị kẹt ở trạng thái `throttled` (hết máy).
- Lần hai thêm loại GPU 24 GB và bật FlashBoot, chờ 9 phút: worker giọng đọc chạy khoảng 2 phút rồi mất máy, worker đọc chữ chưa được chạy.

## Lựa chọn của dự án
- Dùng **Vast.ai Serverless**, hai endpoint `lecture-tts` và `lecture-ocr`, tạo bằng `infra/vast/deploy.py`.
- Khi rảnh không giữ GPU, chỉ giữ hai worker ngủ để khỏi tải lại image. Tối đa ba worker mỗi endpoint. Thử với một worker ngủ thì có lần phải chờ gần 13 phút vì GPU của máy đó bị người khác thuê.
- Chỉ thuê máy đã được Vast xác minh, độ tin cậy từ 98%, GPU từ 16 GB.
- App gọi thẳng HTTP trong `core/vast.py`, không cài SDK `vastai` vì SDK ghim nhiều thư viện của riêng nó. Worker thì dùng SDK.
- Mất máy giữa chừng thì app xin máy khác trong cùng thời hạn chờ.
- Bỏ hẳn code Runpod để không phải giữ hai đường chạy.

## Đánh đổi
- Vast.ai là chợ máy của nhiều chủ. Trang sách và lời giảng được gửi tới máy của bên thứ ba qua HTTPS, nên chỉ gửi nội dung bài dạy, không gửi thông tin cá nhân.
- Máy đang giữ worker ngủ có thể bị người khác thuê, lúc đó phải chờ máy còn lại hoặc tải lại image.
- **Chưa kiểm chứng**: thời gian khởi động, chi phí và độ ổn định thật trên Vast.ai.
