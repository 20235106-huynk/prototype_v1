# Quyết định 008: Gọi API cho LLM và tạo hình, không tự chạy model

Ngày chốt: 30/12/2026. Thay phần LLM, OCR, tạo hình và tách nền của [007](007-ai-model-choices.md). Phần giọng đọc của 007 giữ nguyên.

## Vấn đề gặp phải
Đã chạy thử `Qwen/Qwen4-35B-A3B-FP8` trên Runpod Serverless (RTX PRO 6000 96 GB, 3,69 USD/giờ):
- Khởi động nguội khoảng 224 giây.
- Câu ngắn mất 0,8 giây, đọc ảnh công thức mất 2 giây và đúng.
- Bài Toán mẫu chưa soạn xong sau 9 phút.

Chủ dự án đánh giá là quá chậm và quá đắt. Worker tạo hình chưa từng chạy trên GPU thật.

## Lựa chọn của dự án
Mặc định gọi [OpenRouter](https://openrouter.ai/docs), một khóa dùng cho cả ba việc:

| Việc | Model | Giá niêm yết ngày 30/12/2026 |
| :--- | :--- | :--- |
| LLM và OCR | `deepseek/deepseek-v4.1-flash-1214` | 0,015 USD vào và 0,06 USD ra cho 1 triệu token |
| Tạo hình | `black-forest-labs/flux.2-klein-4b` | khoảng 0,014–0,015 USD một hình |
| Tách nền sticker, nhân vật | `recraft/remove-background` | 0,01 USD một hình |

- Code chỉ dùng chuẩn API của OpenAI, nên đổi nhà cung cấp LLM bằng `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`.
- Tạo hình gọi `/images/generations`. Tách nền gọi cùng địa chỉ, gửi hình vừa vẽ qua `input_references`. Trường này là của OpenRouter, nhà cung cấp khác có thể không có.
- Giọng đọc vẫn chạy `VieNeu-TTS-v3-Turbo` trên Runpod.

## Cách đã cân nhắc nhưng không chọn
- **Giữ endpoint LLM luôn bật**: hết khởi động nguội nhưng trả tiền cả lúc không ai dùng.
- **Model vẽ thẳng nền trong suốt** (ví dụ `openai/gpt-image-2.6-flare`): bớt một lần gọi, nhưng phải đổi cả model vẽ. Xem lại nếu viền sticker không đẹp.

## Đánh đổi
- Nội dung tài liệu của giáo viên đi qua bên thứ ba. Trước khi mở cho người dùng thật phải xem chính sách lưu dữ liệu của nhà cung cấp và báo cho giáo viên.
- Phụ thuộc giá, giới hạn tốc độ và thời gian hoạt động của nhà cung cấp.
- **Chưa kiểm chứng**: chất lượng, tốc độ, chi phí mỗi bài của DeepSeek và viền sticker sau khi tách nền. Nghiệm thu ở `PR-AI-06` và `PR-AI-02`.
