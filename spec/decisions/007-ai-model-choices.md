# Quyết định 007: Chọn model AI cho ba endpoint GPU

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
| Căn phụ đề | `WhisperX` (giữ nguyên) | `Qwen3-ForcedAligner` không hỗ trợ tiếng Việt |

Hai worker dùng chung base image `runpod/pytorch:3.1.1-cu1281-torch280-ubuntu2404`, vì VieNeu v3 chạy GPU cần CUDA từ 12.8.

## Cách đã cân nhắc nhưng không chọn
- **FLUX.3 Image Klein**: hãng đánh giá đẹp hơn, nhưng cần 26–31 GB VRAM, 16 bước và một model 9B viết lại prompt. Giấy phép riêng, phải đồng ý điều khoản mới tải được. Xem lại nếu hình của FLUX.2 không đạt với giáo viên.
- **F5-TTS và bản ViVoice**: giấy phép cấm dùng thương mại.
- **VoxCPM2**: có tiếng Việt, Apache 2.0, khoảng 8 GB VRAM. Giữ làm phương án dự phòng cho TTS.

## Đánh đổi
- Qwen4 FP8 trên L40S 48 GB khá sát và không có trong danh sách GPU của vLLM. Nếu tràn thì phải dùng H100, chi phí cao hơn.
- Base image CUDA 12.8 chỉ chạy trên máy Runpod có driver đủ mới.
- `PR-AI-02` đã đổi `handler.py` sang `Flux2KleinPipeline` và cập nhật mặc định trong `config.py`, `.env.example`, nhưng vẫn **chưa chạy thử trên GPU thật**.
- Các cấu hình của LLM/TTS vẫn chờ nghiệm thu ở `PR-AI-06`.
