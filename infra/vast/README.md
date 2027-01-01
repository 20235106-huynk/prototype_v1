# Máy GPU thuê trên Vast.ai

Giọng đọc (TTS) và đọc chữ trong sách (OCR) chạy chung trên một máy GPU thuê theo giờ, lý do ở [ADR 011](../../spec/decisions/011-gpu-workers-on-vast.md). LLM và tạo hình gọi API của nhà cung cấp ([ADR 009](../../spec/decisions/009-hosted-llm-and-image-api.md)).

| Đường dẫn | Việc |
| :--- | :--- |
| `gpu.py` | Bật, xem và tắt máy |
| `Dockerfile` | Một image chứa cả hai model |
| `tts_worker/` | Giọng đọc, model VieNeu-TTS, cổng 3001 |
| `ocr_worker/` | Đọc chữ trong trang sách, model PaddleOCR-VL, cổng 3002 |
| `common/` | Máy chủ HTTPS và phần khởi động dùng chung |

## Dùng
Lần đầu: tạo tài khoản [Vast.ai](https://cloud.vast.ai/), nạp tiền, tạo khóa API rồi điền vào `VAST_API_KEY` trong `.env`, cùng với:
```env
TTS_MOCK_MODE=false
TTS_PROVIDER="vast"
OCR_MOCK_MODE=false
OCR_PROVIDER="vast"
```

```bash
make gpu-up       # thuê máy, chờ tới khi cả hai model sẵn sàng
make gpu-status
make gpu-down     # trả máy, hết tính tiền
```

App tự tìm máy qua API của Vast.ai, không phải điền địa chỉ. Chưa bật máy thì lần đọc chữ hoặc tạo giọng báo lỗi ngay.

## Tiền
- Tính tiền từ lúc thuê tới lúc trả, kể cả khi không có việc. `gpu.py` chỉ thuê máy dưới 0,45 USD mỗi giờ.
- Quên tắt thì máy **tự trả sau 60 phút** không có việc (đổi bằng `--idle-minutes`).
- Trả máy là xóa hẳn, lần bật sau phải tải lại image.

## Số đo
Đo ngày 31/12/2026 trên RTX A4000 16 GB, 0,093 USD mỗi giờ:

| Việc | Thời gian |
| :--- | ---: |
| Từ lúc thuê tới lúc cả hai model sẵn sàng | 11 phút, chủ yếu để tải image 17,7 GB |
| Đọc 3 câu, khoảng 7 giây tiếng | 4–5 giây |
| Đọc chữ một trang sách Toán, lúc giọng đọc cũng đang chạy | 5–6 giây |

## Đổi image
GitHub Actions (`.github/workflows/gpu-workers.yml`) build, thử và đẩy image lên `ghcr.io/20235106-huynk/lecture-gpu-worker`, tag là mã commit đầy đủ. Package phải để public. Thử bằng `gpu.py up --tag <mã commit>`, chạy được thì sửa `IMAGE_TAG` trong `gpu.py`.

## Giọng đọc — `VieNeu-TTS-v3-Turbo`
- **Model**: [`pnnbao-ump/VieNeu-TTS-v3-Turbo`](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo), âm thanh 48 kHz, đọc xen Anh–Việt, Apache 2.0. Không dùng `F5-TTS` vì giấy phép cấm dùng thương mại.
- Trọng số đóng sẵn trong image (khoảng 360 MB).
- **Đầu vào**: `{"sentences": [...], "voice": "vi-female-1", "speed": 1.0}` hoặc `{"text": "..."}`. Thêm `"format": "flac"` thì tiếng được nén, còn khoảng một phần ba; để trống là WAV.
- **Giọng**: đổi trong bảng `VOICES` của `tts_worker/handler.py`.

| Mã giọng | Giọng VieNeu |
|---|---|
| `vi-female-1` | Ngọc Huyền (nữ, miền Bắc) |
| `vi-male-1` | Minh Quân (nam, miền Bắc) |
| `vi-female-2` | Thùy Dung (nữ, miền Nam) |
| `en-female-1` | Mai Anh (nữ, đọc được tiếng Anh nhưng là giọng Việt) |

## Đọc chữ — `PaddleOCR-VL-1.8`
- **Model**: [`PaddlePaddle/PaddleOCR-VL-1.8`](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8) đọc chữ, công thức và bảng; [`PP-DocLayoutV4`](https://huggingface.co/PaddlePaddle/PP-DocLayoutV4) tìm các khối trên trang. Cả hai Apache 2.0, trọng số đóng sẵn trong image.
- **Đầu vào**: `{"image_base64": "..."}`. **Đầu ra**: `{"markdown": "..."}`; trang không có chữ thì `markdown` rỗng.
- **Đổi sang đọc nhanh hơn**: bỏ `--enforce-eager` trong `handler.py` thì còn 4–5 giây mỗi trang nhưng khởi động mất 2–3 phút.

## Khi máy không lên
`make gpu-up` tự trả máy và in log nếu sau 25 phút chưa sẵn sàng. Model hỏng thì `common/start.sh` tự bật lại, log của máy nằm trên trang web Vast.ai.
