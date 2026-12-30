# Quyết định 007: Chọn model AI cho ba endpoint GPU

> Phần LLM, OCR, tạo hình và tách nền đã được thay bằng [009](009-hosted-llm-and-image-api.md) (30/12/2026). Phần giọng đọc và phụ đề còn hiệu lực.

Ngày chốt: 22/12/2026. Số liệu lấy từ model card, dung lượng file trên Hugging Face và hướng dẫn của vLLM. **Chưa model nào được chạy thử trên Runpod.**

## Vấn đề gặp phải
Cấu hình cũ có hai chỗ không chạy được:
- `FLUX.1-schnell` nặng khoảng 33,5 GB, trong khi worker nạp hết lên card 24 GB.
- `Qwen4-35B-A3B` bản BF16 cần 72,7 GB VRAM, trong khi tài liệu khuyến nghị card 48 GB.

Phần TTS chưa chốt model, và `F5-TTS` là một trong hai lựa chọn dù giấy phép cấm dùng thương mại.

## Lựa chọn của dự án
| Phần | Model | Lý do |
| :--- | :--- | :--- |
| LLM + OCR | `Qwen/Qwen4-35B-A3B-FP8` | Cùng model đã chọn, 39,7 GB VRAM và 20,5 GB RAM máy chủ, Apache 2.0 |
| Tạo hình | `black-forest-labs/FLUX.2-klein-4B` | Khoảng 13 GB VRAM, 4 bước, Apache 2.0 |
| Tách nền hình | `ZhengPeng7/BiRefNet_lite` | Khoảng 2 GB VRAM, mã và trọng số MIT, chạy bằng torch có sẵn. Không dùng RMBG vì cấm dùng thương mại |
| Giọng đọc | `pnnbao-ump/VieNeu-TTS-v3-Turbo` | 48 kHz, 23 giọng ba miền, đọc xen Anh–Việt, Apache 2.0 |
| Mốc thời gian phụ đề | Không dùng model: đọc từng câu rồi đo độ dài âm thanh | Model căn tiếng Việt mặc định của `WhisperX` cấm dùng thương mại (đổi ngày 29/12/2026, xem dưới) |

> Từ 30/12/2026 worker chạy trên Vast.ai với image nền khác, xem [011](011-gpu-workers-on-vast.md).

Hai worker dùng chung base image `runpod/pytorch:3.1.1-cu1281-torch280-ubuntu2404`, vì VieNeu v3 chạy GPU cần CUDA từ 12.8.

## Cập nhật 29/12/2026: bỏ `WhisperX`
Bản đầu của quyết định này giữ `WhisperX` để căn phụ đề. Khi làm `PR-AI-04` mới thấy model căn tiếng Việt mặc định của nó, `nguyenvulebinh/wav2vec2-base-vi-vlsp2020`, có giấy phép CC BY-NC 4.0 (cấm dùng thương mại).

Thay vào đó, TTS đọc từng câu và lấy độ dài thật của mỗi đoạn làm mốc thời gian. Cách làm ở [07, mục 3](../07-technical-challenges-and-solutions.md).
- **Được**: không thêm model, không thêm VRAM, không vướng giấy phép.
- **Mất**: mốc chỉ chính xác ở đầu và cuối câu. Câu dài phải chia nhiều dòng phụ đề thì mốc giữa câu vẫn là ước lượng.
- **Chưa kiểm chứng**: đọc rời từng câu có làm giọng kém liền mạch hay không. Phải nghe thử trước khi gộp `PR-AI-04`.

## Cách đã cân nhắc nhưng không chọn
- **WhisperX**: lý do ở mục trên. `Qwen3-ForcedAligner` thì không hỗ trợ tiếng Việt.
- **FLUX.3 Image Klein**: hãng đánh giá đẹp hơn, nhưng cần 26–31 GB VRAM, 16 bước và một model 9B viết lại prompt. Giấy phép riêng, phải đồng ý điều khoản mới tải được. Xem lại nếu hình của FLUX.2 không đạt với giáo viên.
- **F5-TTS và bản ViVoice**: giấy phép cấm dùng thương mại.
- **VoxCPM2**: có tiếng Việt, Apache 2.0, khoảng 8 GB VRAM. Giữ làm phương án dự phòng cho TTS.

## Đánh đổi
- Qwen4 FP8 trên L40S 48 GB khá sát và không có trong danh sách GPU của vLLM. Nếu tràn thì phải dùng H100, chi phí cao hơn.
- Base image CUDA 12.8 chỉ chạy trên máy Runpod có driver đủ mới.
- `PR-AI-02` đã đổi `handler.py` sang `Flux2KleinPipeline` và cập nhật mặc định trong `config.py`, `.env.example`, nhưng vẫn **chưa chạy thử trên GPU thật**.
- Các cấu hình của LLM/TTS vẫn chờ nghiệm thu ở `PR-AI-06`.
