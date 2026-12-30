# Quyết định 011: Chạy giọng đọc và đọc chữ trên Vast.ai thay cho Runpod

Ngày chốt: 30/12/2026. Thay nơi chạy GPU trong [001](001-hybrid-cloud-cost.md), [007](007-ai-model-choices.md) và [010](010-paddleocr-vl-for-ocr.md). Model giữ nguyên.

## Vấn đề gặp phải
Hai lần gọi thử endpoint Runpod ngày 30/12/2026 đều không có kết quả:
- Lần một chờ 8 phút, worker giọng đọc bị kẹt ở trạng thái `throttled` (hết máy).
- Lần hai thêm loại GPU 24 GB và bật FlashBoot, chờ 9 phút: worker giọng đọc chạy khoảng 2 phút rồi mất máy, worker đọc chữ chưa được chạy.

Sau đó thử Vast.ai Serverless (30–31/12/2026). Giọng đọc chạy được, nhưng:
- Muốn khỏi tải lại image thì phải giữ worker ngủ và trả tiền ổ đĩa cả tháng, ước tính khoảng 19 USD cho hai endpoint kể cả khi không ai dùng.
- Máy của worker ngủ bị người khác thuê thì phải chờ, có lần gần 13 phút.
- Số dư phải từ 10 USD mới tạo được endpoint thứ hai.

## Lựa chọn của dự án
- **Thuê thẳng một máy GPU theo giờ** trên Vast.ai, bật khi cần và trả khi xong bằng `infra/vast/gpu.py`.
- **Một image, một máy cho cả hai model.** Mỗi model là một chương trình riêng, cổng riêng, nên đọc một cuốn sách dài không chặn giọng đọc.
- Máy tự trả sau 60 phút không có việc.
- App tìm máy theo nhãn `lecture-gpu` qua API của Vast, gọi bằng HTTPS với khóa tính từ `VAST_API_KEY`. Không gửi khóa tài khoản tới máy thuê.
- Chỉ thuê máy đã được Vast xác minh, độ tin cậy từ 99%, GPU từ 16 GB.
- Bỏ hẳn code Runpod và code serverless để không phải giữ nhiều đường chạy.

## Đánh đổi
- Phải có người bật máy trước khi dùng. Chưa bật thì giọng đọc và đọc chữ báo lỗi. Khi có người dùng thường xuyên thì cần xem lại.
- Mỗi lần bật chờ khoảng 10 phút, chủ yếu để tải image.
- Chỉ có một máy: nhiều người dùng cùng lúc thì việc phải xếp hàng.
- Vast.ai là chợ máy của nhiều chủ. Trang sách và lời giảng được gửi tới máy của bên thứ ba qua HTTPS, nên chỉ gửi nội dung bài dạy, không gửi thông tin cá nhân.
