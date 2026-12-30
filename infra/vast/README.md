# Worker GPU trên Vast.ai Serverless

Giọng đọc (TTS) và đọc chữ trong sách (OCR) chạy trên Vast.ai, lý do ở [ADR 011](../../spec/decisions/011-gpu-workers-on-vast.md). LLM và tạo hình gọi API của nhà cung cấp ([ADR 009](../../spec/decisions/009-hosted-llm-and-image-api.md)).

| Đường dẫn | Việc |
| :--- | :--- |
| `tts_worker/` | Giọng đọc, model VieNeu-TTS |
| `ocr_worker/` | Đọc chữ trong trang sách, model PaddleOCR-VL |
| `common/` | Phần nối với Vast.ai, chép vào cả hai image |
| `deploy.py` | Tạo hoặc cập nhật endpoint |

## Tạo endpoint
1. Tạo tài khoản [Vast.ai](https://cloud.vast.ai/), nạp tiền (ngày 31/12/2026, Vast đòi số dư từ 10 USD mới cho tạo endpoint thứ hai), tạo khóa API rồi điền vào `VAST_API_KEY` trong `.env`.
2. Lấy mã commit có image: GitHub Actions (`.github/workflows/gpu-workers.yml`) build, thử và đẩy image lên `ghcr.io/20235106-huynk/`, tag là mã commit đầy đủ. Package phải để public.
3. Chạy (cũng dùng lệnh này để đổi sang image mới):
   ```bash
   VAST_API_KEY=... uv run infra/vast/deploy.py <mã commit>
   ```
4. Trong `.env`:
   ```env
   TTS_MOCK_MODE=false
   TTS_PROVIDER="vast"
   OCR_MOCK_MODE=false
   OCR_PROVIDER="vast"
   ```

Không tạo endpoint bằng trang web với số mặc định: mặc định luôn giữ một GPU chạy, tốn tiền cả lúc không ai dùng.

## Tiền và tốc độ
- Mỗi endpoint giữ **hai worker ngủ** để khỏi tải lại image: lúc ngủ chỉ trả tiền ổ đĩa. Chỉ giữ một thì khi người khác thuê mất GPU của máy đó, giáo viên phải chờ tới lúc máy trống. GPU tính tiền từ lúc worker bắt đầu nạp model tới khi rảnh khoảng 60 giây.
- Tối đa **ba worker** mỗi endpoint, sửa trong `SCALING` của `deploy.py`.
- Tải image và gửi dữ liệu tính tiền băng thông theo giá của từng máy.
- Muốn dừng hẳn mọi chi phí thì xóa endpoint cùng các instance của nó trên trang web Vast.ai.
- **Chưa đo** thời gian khởi động và chi phí thật trên Vast.ai. Số đo ở nơi khác:

| Worker | Khởi động khi đã có image | Tốc độ | Đo ở |
| :--- | ---: | ---: | :--- |
| Giọng đọc | 16–18 giây | – | RTX A4500, 23/12/2026 |
| Đọc chữ | khoảng 70 giây | 6–7 giây mỗi trang | Colab T4, 30/12/2026 |

## Giọng đọc — `VieNeu-TTS-v3-Turbo`
- **Model**: [`pnnbao-ump/VieNeu-TTS-v3-Turbo`](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo), âm thanh 48 kHz, đọc xen Anh–Việt, Apache 2.0. Không dùng `F5-TTS` vì giấy phép cấm dùng thương mại.
- **Máy**: GPU từ 16 GB, CUDA từ 12.8. Trọng số đóng sẵn trong image (khoảng 360 MB).
- **Đầu vào**: `{"sentences": [...], "voice": "vi-female-1", "speed": 1.0}` hoặc `{"text": "..."}`.
- **Giọng**: đổi trong bảng `VOICES` của `tts_worker/handler.py`.

| Mã giọng | Giọng VieNeu |
|---|---|
| `vi-female-1` | Ngọc Huyền (nữ, miền Bắc) |
| `vi-male-1` | Minh Quân (nam, miền Bắc) |
| `vi-female-2` | Thùy Dung (nữ, miền Nam) |
| `en-female-1` | Mai Anh (nữ, đọc được tiếng Anh nhưng là giọng Việt) |

## Đọc chữ — `PaddleOCR-VL-1.8`
- **Model**: [`PaddlePaddle/PaddleOCR-VL-1.8`](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8) đọc chữ, công thức và bảng; [`PP-DocLayoutV4`](https://huggingface.co/PaddlePaddle/PP-DocLayoutV4) tìm các khối trên trang. Cả hai Apache 2.0, trọng số đóng sẵn trong image.
- **Máy**: GPU từ 16 GB, CUDA từ 12.9, ít nhất 4 nhân CPU.
- **Đầu vào**: `{"image_base64": "..."}`. **Đầu ra**: `{"markdown": "..."}`; trang không có chữ thì `markdown` rỗng.
- **Đổi sang đọc nhanh hơn**: bỏ `--enforce-eager` trong `handler.py` thì còn 4–5 giây mỗi trang nhưng khởi động mất 2–3 phút.

## Khi worker không lên
Mở instance trên trang web Vast.ai và xem log. Worker chạy thử một việc mẫu trước khi nhận việc thật, nên model hỏng sẽ báo lỗi ngay trong log lúc khởi động.
