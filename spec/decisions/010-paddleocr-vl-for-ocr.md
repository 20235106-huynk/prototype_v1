# Quyết định 010: Đọc chữ trong sách bằng PaddleOCR-VL

Ngày chốt: 30/12/2026. Thay phần OCR của [009](009-hosted-llm-and-image-api.md). LLM và tạo hình vẫn gọi API. Worker chạy trên Vast.ai, xem [011](011-gpu-workers-on-vast.md).

## Vấn đề gặp phải
LLM đọc ảnh trang sách có lúc "suy nghĩ" mãi tới 131.072 token rồi trả về rỗng. 6 trong 44 lần gọi mất từ 206 giây trở lên. Ứng dụng lưu trang rỗng đó như đã đọc xong, nên bài giảng thiếu nội dung mà không ai biết.

## Kết quả so sánh
`sgk_toán_10.pdf` trang 7–12 (khoảng 2.000 từ), ảnh 150 dpi, Colab GPU T4. Từ sai dấu tính so với bản LLM đọc, không phải so với bản gõ tay.

| Cách đọc | Từ sai dấu | Giây mỗi trang |
| :--- | ---: | ---: |
| MinerU 4.5.7 `basic` | mất phần lớn dấu | 2–3 |
| MinerU 4.5.7 `standard` | 51 | 3–4 |
| MinerU 4.5.7 `advanced` | 56 | 9–10 |
| **PaddleOCR-VL-1.8, bản worker đang dùng** | **3** | **6–7** |
| LLM, tắt suy nghĩ | 0 | 2–19 |

## Lựa chọn của dự án
- Worker `infra/vast/ocr_worker`: PP-DocLayoutV4 tìm các khối trên trang (CPU), PaddleOCR-VL-1.8 đọc chữ (GPU). Cả hai theo giấy phép Apache 2.0.
- Worker chọn khởi động nhanh (khoảng 70 giây) thay vì đọc nhanh nhất: dò bố cục trên GPU và cho vLLM biên dịch thì còn 2–3 giây mỗi trang, nhưng image nặng hơn và khởi động mất 2–3 phút.
- Mỗi trang là một job, nên giữ được số trang và tiến độ.
- Endpoint có thể đang ngủ nên trang nào cần OCR cũng được đọc nền, kể cả khi chỉ tải một ảnh.
- Lần đọc bị dở hoặc job lỗi thì đọc lại một lần. Vẫn lỗi thì báo rõ trang nào, không coi là đã đọc. Trang chỉ có hình trả về rỗng là bình thường.
- LLM vẫn dùng được làm dự phòng với `OCR_PROVIDER="vlm_openai"`: có trần 8.000 token và tắt suy nghĩ khi nhà cung cấp hỗ trợ.

## Cách đã cân nhắc nhưng không chọn
- **MinerU**: sai dấu làm đổi nghĩa ("phủ định" thành "phù định", "tứ giác" thành "tú giác"), tăng độ nét ảnh không đỡ. Giấy phép buộc ghi rõ sản phẩm có dùng MinerU.
- **Giữ LLM làm mặc định**: đúng dấu nhất, nhưng thời gian mỗi trang rất dao động.

## Đánh đổi
- Lần đọc đầu sau khi endpoint ngủ phải chờ khởi động nguội.
- Model đôi khi dính chữ ("câukhông") hoặc gộp các ý a, b, c vào một dòng.
- **Chưa kiểm chứng**: sách Ngữ văn, ảnh chụp mờ hoặc nghiêng, và tốc độ trên GPU của Vast.ai.
