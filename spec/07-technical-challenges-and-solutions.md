# 07. Giải Pháp Kỹ Thuật Cụ Thể Cho 7 Thách Thức Lớn

Tài liệu này tổng hợp các giải pháp thực chiến (kết hợp đối chiếu tài liệu chính thức của **vLLM, Remotion, Runpod, Docling/MinerU và ARQ**) để xử lý triệt để 7 bài toán khó nhất của dự án. Mỗi mục đều đi kèm cấu hình hoặc mẫu code gắn trực tiếp vào kiến trúc hiện tại.

---

## 1. Tài liệu PDF học thuật 2 cột, nhiều công thức Toán & tốc độ soạn bài dài

### Phân tích lựa chọn công cụ (Docling vs MinerU vs PyMuPDF)
- **PyMuPDF (`fitz`)**: Rất nhanh trên CPU nhưng đọc PDF 2 cột kiểu báo cáo IEEE/ACM hay bị ghép nhầm dòng cột trái sang cột phải, công thức toán phức tạp (`∑, ∫`) dễ vỡ thành ký tự rác.
- **IBM Docling (Giấy phép MIT)**: Chạy tốt ngay trên **CPU VPS**, dùng mô hình *TableFormer* xuất bảng ra chuẩn Markdown sạch sẽ, không vướng điều khoản thương mại.
- **MinerU (Đứng đầu OmniDocBench về Toán/LaTeX)**: Tách bố cục 2 cột và chuyển công thức thành `$$ ... $$` chính xác nhất hiện nay, nhưng cần GPU (chạy VLM ~1.2B) và dùng giấy phép Apache 2.0 có kèm điều khoản ghi nguồn / ngưỡng doanh thu lớn.

> **Quyết định (2026-12-23)**: giữ cách đọc hiện tại, tức PyMuPDF cho trang có lớp chữ và Qwen Vision cho trang scan, ảnh chụp. Dùng MinerU hoặc Docling để tiền xử lý tài liệu là **hướng cải tiến sau này**, chưa có thẻ công việc. Chỗ nối đã có sẵn (`PARSER_BACKEND`, `PARSER_SERVICE_URL`). Trước khi chuyển, nên so sánh trên trang sách giáo khoa thật (công thức, bảng, 2 cột, scan), vì chất lượng các cách đọc chưa được đo.

### Giải pháp cụ thể: Bộ định tuyến độ phức tạp trang (`Page Complexity Router`) + Soạn song song theo chương
1. **Chỉ gọi Vision/Docling cho những trang thực sự khó** tại [parser.py](../apps/api/app/domains/materials/parser.py):
   - Duyệt nhanh từng trang bằng `page.get_text("blocks")` của PyMuPDF (<15ms/trang):
     - Nếu trang chỉ có 1 cột chữ sạch và không chứa ký tự toán học lỗi (`\ufffd`, mật độ ký hiệu rời rạc cao) → lấy text trực tiếp trên CPU.
     - Nếu phát hiện **2 cột song song** (các block chữ có tọa độ `x0` chia làm 2 dải trái/phải rõ rệt) hoặc **mật độ chữ thấp / lỗi font công thức** → mới cắt trang đó gửi sang **Docling CPU** (cho bảng biểu) hoặc **Qwen4 Vision OCR** (cho công thức toán).
2. **Chạy song song bước Soạn & Kiểm tra chéo giữa các chương** tại [composer.py](../apps/api/app/domains/lectures/composer.py):
   - Sau khi Bước 1 (`_plan_curriculum`) chốt xong dàn ý các chương và mã mục `sec_XX`, các chương hoàn toàn độc lập về mặt nguồn dữ liệu. Các phần được soạn song song (`PR-PIPE-03`) có giới hạn `asyncio.Semaphore(AGENT_CHAPTER_BATCH_SIZE)` (và đánh lại `slide_number` ở bước gộp cuối) để giảm thời gian chờ LLM. Mức giảm chưa đo với model thật (`PR-AI-06`).
   - Trong một phần, slide được viết nối tiếp qua nhiều lượt gọi. Tài liệu nguồn đứng đầu prompt và giống nhau giữa các lượt để máy chủ LLM dùng lại phần đã đọc (prefix cache).

---

## 2. Chống lỗi JSON từ Reasoning LLM & Chống tràn chữ khỏi khung 16:9

### Giải pháp A: Bật XGrammar Guided Decoding + Reasoning Parser trên vLLM
Thay vì chỉ dùng `response_format={"type": "json_object"}` rồi cắt thẻ `<think>` bằng regex ở [composer.py](../apps/api/app/domains/lectures/composer.py), cấu hình trực tiếp trên Runpod vLLM worker:
1. **Tham số khởi chạy vLLM**:
   ```bash
   --reasoning-parser qwen4 --structured-outputs-config.backend xgrammar
   ```
   Cơ chế này cho phép model suy nghĩ tự do bên trong `<think>...</think>` (`message.reasoning`), và ngay khi thẻ `</think>` đóng lại, động cơ **XGrammar** sẽ khóa xác suất token (logit masking) theo đúng JSON Schema — triệt tiêu 100% lỗi thiếu dấu phẩy, sai tên trường hay dư chữ ngoài ngoặc.
2. **Cập nhật lời gọi OpenAI client trong Python**:
   ```python
   response_format={
       "type": "json_schema",
       "json_schema": {
           "name": "chapter_slides_draft",
           "schema": ChapterSlidesDraft.model_json_schema(),
           "strict": True,
       },
   }
   ```
   Đã có trong `_call_structured_llm`, bật bằng `LLM_STRUCTURED_OUTPUT_MODE=json_schema` (mặc định `json_object`). XGrammar cấm mọi trường không có trong schema, nên trường nào giấu khỏi prompt (như `figure`) phải được thêm lại vào schema gửi đi. Chưa thử với model thật (`PR-AI-06`).
3. **Sửa JSON một lần**: câu trả lời vẫn sai cấu trúc thì gửi lại đúng một yêu cầu kèm lỗi của Pydantic ở `temperature=0`; vẫn sai thì báo lỗi.

### Giải pháp B: Tự động co cỡ chữ trên `<SlideCanvas />`
Đã làm bằng thang cỡ chữ theo độ dài nội dung, không đo DOM: xem các hàm `resolve*Typography` trong [SlideCanvas.tsx](../packages/design-system/src/components/SlideCanvas.tsx).

---

## 3. Đồng bộ Giọng đọc Song ngữ Việt–Anh & Phụ đề khớp theo từng câu

### Giải pháp A: Chọn `VieNeu-TTS-v3-Turbo` + Tiền xử lý chuỗi đọc
1. **Model đọc song ngữ (Code-Switching)**: Tại [tts_worker/handler.py](../infra/runpod/tts_worker/handler.py), dùng **`pnnbao-ump/VieNeu-TTS-v3-Turbo`** (huấn luyện trên khoảng 10.000 giờ tiếng Anh–Việt, 48 kHz, chạy trên CPU qua ONNX hoặc GPU qua PyTorch). Không dùng `F5-TTS` và bản ViVoice vì giấy phép cấm dùng thương mại. Xem [ADR 007](decisions/007-ai-model-choices.md).
2. **Bộ lọc chuẩn hóa văn bản (`tts_normalizer.py`)** chạy trước khi gửi sang TTS:
   - Xóa ký hiệu Markdown còn sót (`**`, `` ` ``, `#`).
   - Đổi `>=`, `<=`, `!=`, `=>`, `<=>` sang `≥`, `≤`, `≠`, `⇒`, `⇔`, vì bộ đọc `sea-g2p` có sẵn trong VieNeu đọc sai dạng gõ bằng bàn phím. `%`, `m²` và công thức thì `sea-g2p` tự đọc.
   - Cách đọc phụ thuộc ngữ cảnh (như `→`) do LLM viết thành lời ngay trong `narration_script`.

### Giải pháp B: Đọc từng câu để lấy mốc thời gian phụ đề
*(làm ở `PR-AI-04`)* VieNeu trả về cả chuỗi âm thanh, không kèm thời gian đọc của từng từ. Thay vì thêm một model căn chỉnh, TTS đọc từng câu và lấy độ dài thật của mỗi đoạn. Lý do không dùng `WhisperX`: xem [ADR 007](decisions/007-ai-model-choices.md).
1. **Backend tách câu** từ `narration_script` gốc, câu quá ngắn thì ghép với câu kế bên. Mỗi câu được chuẩn hóa riêng rồi gửi cả danh sách trong **một** job TTS, nên số job không tăng.
2. **`tts_worker` đọc lần lượt từng câu**, nối lại kèm khoảng nghỉ, và trả `segments: [{"start": 0.0, "end": 2.4}, ...]` theo đúng thứ tự câu. Mốc được tính trên âm thanh sau khi đã đổi tốc độ đọc.
3. **Backend ghép mốc với câu gốc** thành `captions: [{"text", "start", "end"}]`. Phụ đề vì vậy hiện đúng chữ của giáo viên, không phải chữ đã chuẩn hóa để đọc.
4. **`captions` được lưu cạnh file âm thanh**, vì lần dựng sau lấy lại âm thanh theo `audio_hash` mà không gọi TTS. Không đổi cách tính `audio_hash`: phí cập nhật video dựa vào mã này, đổi là giáo viên bị tính lại tiền cho slide không sửa.
5. **[LectureComposition.tsx](../packages/design-system/src/video/LectureComposition.tsx)** chọn câu theo `currentTime = frame / fps`. Câu dài hơn một dòng phụ đề thì chia theo độ dài chữ, trong khoảng thời gian của chính câu đó.
6. **Giọng lưu theo từng câu.** Dựa vào `segments`, backend cắt âm thanh thành từng câu và lưu ở `audio/{hash của câu}`, cạnh bản cả slide. Lần sau chỉ gửi các câu còn thiếu, rồi nối với câu đã có, chừa khoảng nghỉ 0,5 giây (chia cho tốc độ đọc) như `tts_worker`. Mốc phụ đề tính lại từ chỗ nối. Không cần đổi image của worker.
7. **Đọc lại một câu không đổi chữ** tăng số lần đọc của câu đó trong `voice_takes` của slide. Số này chỉ vào `audio_hash` và `input_hash` khi khác 0, nên bài cũ giữ nguyên mã.

TTS không trả `segments` (HTTP, worker bản cũ) thì lần đọc đầu chỉ có bản cả slide, chưa có bản từng câu. **Chưa kiểm chứng** với giọng thật: chỗ nối và độ lệch âm lượng giữa câu đọc lại với câu bên cạnh.

Không có `captions` (âm thanh cũ, chế độ giả lập, TTS qua HTTP, worker bản cũ) thì chia thời gian theo số câu như hiện nay.

---

## 4. Cắt giảm 60% RAM của Headless Chromium trên CPU VPS 8 GB

Theo tài liệu vận hành trên Linux/Docker của Remotion, có 3 nguyên nhân ngầm làm Chromium gây tràn RAM (OOM) trong container:
1. Docker mặc định chỉ cấp **64 MB** cho `/dev/shm` khiến Chromium thiếu bộ nhớ chia sẻ và crash ngang.
2. Tham số `mediaCacheSizeInBytes` của `renderMedia()` mặc định chiếm tới **50% RAM còn trống** (tức khoảng 4 GB trên VPS 8 GB). Ngân sách này chỉ dùng cho `<Video>` và `<Audio>` của `@remotion/media`; `LectureComposition` hiện dùng `<Audio>` của `remotion` nên chưa bị ảnh hưởng, giới hạn là để sẵn.
3. Tham số `concurrency` mặc định mở số tab bằng nửa số nhân CPU (tối đa 8).

### Cấu hình khắc phục trực tiếp
1. **Trong [docker-compose.yml](../docker-compose.yml) và [docker-compose.prod.yml](../docker-compose.prod.yml)** (dịch vụ `renderer`): `shm_size: "1gb"`. Trong `docker-compose.prod.yml`, đặt trần RAM (`mem_limit`): `renderer` `3000m`, `api` `1536m`, `worker` `1536m`, `web` `512m` (`api` và `worker` đọc file trong tiến trình con nên cần trần RAM đủ lớn để không từ chối file nặng). Xem trạng thái sức khỏe qua `docker compose -f docker-compose.prod.yml ps` và mức RAM thực tế qua `docker stats` (lưu ý Docker Compose chỉ đánh dấu `unhealthy`, không tự khởi động lại container).
2. **Trong [apps/renderer/src/server.ts](../apps/renderer/src/server.ts)**: `concurrency` tối đa 2 (máy 1 nhân thì 1, vì Remotion báo lỗi khi vượt số nhân), `mediaCacheSizeInBytes` 256 MB, `gl: "swiftshader"`. Remotion không có tùy chọn `args` để thêm cờ tùy ý; `--no-zygote` đã được Remotion tự thêm.

Chromium bị hệ điều hành tắt vì hết RAM thì Remotion thử lại một lần rồi báo lỗi; renderer trả 500 và worker chuyển sang FFmpeg.

---

## 5. Rút ngắn Cold Start trên Runpod Serverless từ ~60s xuống <12s

Đối chiếu với hướng dẫn tối ưu container chính thức của Runpod, [image_worker/Dockerfile](../infra/runpod/image_worker/Dockerfile) và [tts_worker/Dockerfile](../infra/runpod/tts_worker/Dockerfile) đã chuyển từ `nvidia/cuda` tự cài torch (layer ~3.5 GB phải tải lại ở mỗi máy mới) sang base image có sẵn của Runpod (`PR-AI-01`).

### Ba bước tối ưu tốc độ bật GPU
1. **Đổi sang Base Image có sẵn trong cache của máy chủ Runpod**:
   Dùng `FROM runpod/pytorch:3.1.1-cu1281-torch280-ubuntu2404`. Máy nào đã có sẵn các layer PyTorch + CUDA thì chỉ phải tải phần code Python mỏng bên trên; tag này có sẵn trên bao nhiêu máy Runpod thì chưa kiểm chứng, nên `PR-AI-01` phải đo cold start thật. Chọn máy hỗ trợ CUDA 12.8 trở lên.
2. **Bật tính năng `Cached Models` trên Runpod Endpoint**:
   Khai báo sẵn `Qwen/Qwen4-35B-A3B-FP8` và `black-forest-labs/FLUX.2-klein-4B` trong mục *Cached Models* khi tạo Serverless Endpoint. Runpod sẽ ưu tiên điều phối job vào các máy vật lý đã có sẵn trọng số model trên ổ NVMe nội bộ (`/runpod-volume/huggingface-cache`), bỏ qua hoàn toàn bước tải hàng chục GB qua mạng.
3. **Giữ LLM còn nóng giữa các bước bằng idle timeout (`PR-AI-05`)**:
   Endpoint LLM đặt idle timeout **60 giây**, bật FlashBoot và workers min 0. Lúc tải tài liệu lên LLM đã được gọi để tóm tắt mục, nên worker thường còn sống khi giáo viên bấm soạn dàn ý sau đó 10–25 giây. 60 giây là ước tính, đo lại ở `PR-AI-06`; thời gian worker chờ vẫn bị tính tiền. Lúc demo thì tạm đặt 1 worker luôn bật, xong trả về 0. Không ping GPU: `GET /health` của Runpod chỉ trả số liệu, không bật worker.

---

## 6. Phục hồi khi Worker bị Crash cứng (`SIGKILL`) & Chống hoàn tiền trùng

### Lỗ hổng của ARQ khi gặp `SIGKILL`
Khác với lỗi Python thông thường (vào được khối `except` để hoàn credit), nếu container `worker` bị hệ điều hành giết đột ngột bởi `SIGKILL` (mã thoát 137 do cạn RAM hoặc mất điện máy chủ), tiến trình biến mất ngay lập tức. ARQ không có bộ quét heartbeat chủ động mà giữ khóa `arq:in-progress:<job_id>` cho tới hết `job_timeout` (30 phút), làm bài giảng bị treo ở trạng thái đang chạy và người dùng mất credit.

### Giải pháp 3 lớp: Checkpoint + Cron Reaper + Khóa chống hoàn tiền kép
1. **Lưu Checkpoint sau từng chặng lớn** tại [workers/runs/](../apps/api/app/workers/runs/):
   - Việc tách `outline`, `slides`, `narration`, `video` thành các lần chạy riêng ([11-user-flow.md](11-user-flow.md)) đã là checkpoint lớn nhất: video lỗi không đụng tới slide. Bên trong từng lần chạy, phần đã tốn tiền được giữ lại:
     - `slides`: soạn xong chữ thì lưu bản nháp vào `lecture_jobs.deck_snapshot`, kèm dấu vết của dàn ý, tài liệu và tùy chọn đã đưa cho AI. Đầu vào đổi thì bỏ bản nháp và soạn lại. Lần chạy xong, lỗi hay bị dừng thì xóa bản nháp.
     - `image`: vẽ xong hình nào thì ghi khóa hình đó vào `run_input.image_keys`.
     - `video`: âm thanh lưu theo `audio_hash`, nên đoạn đã đọc được lấy lại từ kho.
   - **Worker dừng giữa chừng** thì ARQ chạy lại lần chạy: worker nhận `SIGTERM` (deploy) thì ARQ hủy job và giữ nó trong hàng đợi; worker bị `SIGKILL` thì ARQ chạy lại khi khóa `arq:in-progress` hết hạn, nếu lần chạy chưa bị thu hồi. Chạy lại không trừ thêm credit.
   - **Lỗi tạm thời** thì `@lecture_run` tự chạy lại đúng một lần, trong cùng job ARQ, sau 10 giây (`RETRY_DELAY_SEC`):
     - Lỗi nào là tạm thời được định nghĩa ở một chỗ, [core/temporary_errors.py](../apps/api/app/core/temporary_errors.py): mất kết nối, hết giờ chờ một lệnh gọi, `429`, `502`, `503`, `504`. Lỗi khác thì chuyển `failed` và hoàn tiền ngay.
     - Trước khi chờ, worker ghi `run_input.retried = true` và đưa `status` về `queued` trong một giao dịch. Worker chết lúc nào thì lượt sau cũng thấy là đã dùng lượt chạy lại. Đang chờ mà giáo viên bấm Dừng thì hoàn đủ như khi còn trong hàng đợi.
     - Hai lượt và lúc chờ dùng chung thời hạn `RUN_TIMEOUT_SEC`, nên `job_timeout` và mốc 25 phút của reaper không đổi.
     - `image`: còn hình lỗi tạm thời thì chạy lại, chỉ vẽ hình còn thiếu; sau đó vẫn thiếu mới hoàn phần hình lỗi. `narration`: chỉ chạy lại khi không viết được slide nào, vì chạy lại là viết lại tất cả.
     - `outline`, `narration` và phần `slides` chưa soạn xong chữ không có bản lưu dở, nên lượt chạy lại gọi LLM lại từ đầu.
     - `video`: renderer lỗi thì ghép ảnh tĩnh bằng FFmpeg ngay trong lượt đó, không chạy lại.
   - Không ghi được checkpoint vì DB lỗi thì worker chỉ ghi log và làm tiếp; nếu phải chạy lại thì phần đó làm lại từ đầu.
   - Mỗi lần chạy có tối đa **5 lượt** (`max_tries` mặc định của ARQ), tính cả các lượt bị `SIGTERM` hay `SIGKILL` cắt ngang. Tới lượt thứ 6, ARQ bỏ việc khỏi hàng đợi mà không gọi hàm `run_<kind>`, nên `@lecture_run` không hoàn tiền được. `reap_stale_jobs` ở dưới sẽ đặt `failed` và hoàn tiền sau khi lần chạy im lặng quá 25 phút (quét mỗi 5 phút); trong lúc đó bài vẫn hiện là đang chạy.
2. **Tạo Cron quét Job mồ côi (`reap_stale_jobs`)** ngay trong `WorkerSettings` ([workers/settings.py](../apps/api/app/workers/settings.py)):
   - Dùng `arq.cron(reap_stale_jobs, minute={0, 5, 10, ...})` chạy mỗi 5 phút: tìm các dòng trong `lecture_jobs` chưa kết thúc (`status NOT IN ('completed', 'failed', 'cancelled')`) nhưng `updated_at < now() - 25 minutes` → tự chuyển lần chạy sang `failed` và hoàn `credit_cost` của chính lần chạy đó. Bài giảng (`lectures`) giữ nguyên nội dung.
   - Worker làm mới `updated_at` mỗi 15 giây trong suốt lần chạy, nên `updated_at` cũ nghĩa là worker đã chết. Cùng nhịp đó, worker thấy lần chạy đã bị dừng thì hủy luôn phần đang chờ. Không dựa vào khóa `arq:in-progress:run:<id>` để biết worker còn sống, vì khóa này vẫn còn sau `SIGKILL`.
   - Lần chạy còn `queued`, nằm trong hàng đợi và chưa có khóa `arq:in-progress` là đang chờ tới lượt, không thu hồi dù chờ lâu. Lần chạy đã bắt đầu mà im lặng quá 25 phút thì luôn thu hồi: khóa của worker đã chết hết hạn sau khoảng 31 phút, từ đó chỉ nhìn Redis thì nó cũng giống đang chờ. Bảng `curricula` phân biệt bằng `extraction_started_at`.
   - Worker chết khi lần chạy đã gần hết `job_timeout` thì ARQ có thể chạy lại trước khi bị thu hồi; lần chạy lại dùng tiếp khoản đã thu.
3. **Chống hoàn tiền 2 lần (Idempotent Refund)** tại bảng `credit_transactions`:
   - Cột `idempotency_key` có Unique Index (`PR-CORE-02`):
     ```sql
     CREATE UNIQUE INDEX uq_credit_transactions_idempotency_key
     ON credit_transactions (idempotency_key);
     ```
     Hoàn tiền khi lỗi luôn dùng khóa `job_fail_refund:{job_id}`. Các khoản hoàn khác, như hình bị lỗi trong lần chạy `image`, có khóa riêng.
   - Nhờ ràng buộc ngay ở tầng Database này, dù worker chính và cron quét dọn có vô tình chạy chạm nhau thì một lần chạy lỗi cũng **chỉ được hoàn tiền tối đa đúng 1 lần**.

---

## 7. Chống lỗi chữ tiếng Việt trên hình AI, tách nền PNG trong suốt & khử phí GPU lặp lại

Khi dùng `FLUX.2-klein-4B` sinh hình minh họa cho slide, có 3 vấn đề thực tế: (1) model sinh ảnh viết chữ tiếng Việt có dấu hoặc ký hiệu toán bên trong ảnh rất hay sai chính tả, (2) ảnh chữ nhật có nền màu cố định sẽ bị lạc tông khi giáo viên đổi slide từ nền Tối sang nền Sáng, và (3) nhiều bài giảng cùng môn thường lặp lại các khái niệm giống nhau (*ti thể*, *lăng kính*, *nhân vật hội thoại*).

### Giải pháp kết hợp 3 bước (chi tiết kiến trúc tại [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md))
1. **Tách chữ ra khỏi ảnh (`Text-Free Prompt` + React Overlay)**:
   - Mọi nhãn tiếng Việt, mũi tên quy trình và công thức đều vẽ bằng các khối `SlideElement` (React / SVG / KaTeX) trong `packages/design-system`.
   - *(làm ở `PR-LIB-03`)* Prompt gửi sang `image_worker` tự động nối `SubjectPack.visual_style_prompt` kèm hậu tố khóa `"isolated subject on plain background, no text, no labels, no numbers, no watermark"`. Nhờ không dính chữ trong ảnh, một hình minh họa dùng lại được cho cả bài giảng Tiếng Việt lẫn Tiếng Anh.
2. **Tách nền PNG kênh Alpha (`RGBA`) ngay trên GPU Worker**:
   - Nạp sẵn model tách nền nhẹ (`BiRefNet-lite` hoặc `rembg` ONNX/PyTorch) một lần ở cấp module trong [image_worker/handler.py](../infra/runpod/image_worker/handler.py). Với các hình dạng `sticker`, `character`, bước xóa phông trên GPU chỉ tốn **~0.2–0.4 giây**, xuất ra ảnh PNG nền trong suốt đặt tiệp màu trên mọi theme Sáng/Tối.
3. **Tra cứu ngữ nghĩa bằng `pgvector` trước khi gọi Runpod (`Lookup-Before-Generate`)**:
   - Lúc soạn slide, worker chỉ tìm trong kho; không thấy thì để khung chờ. Runpod chỉ được gọi khi giáo viên bấm tạo hình. Để tìm, worker nhúng chuỗi khái niệm bằng `BAAI/bge-m3` (`Vector(1024)`) và tìm trong bảng `visual_elements` (chỉ mục `HNSW`, lọc `status != 'hidden'` và khớp `subject_pack` hoặc `'shared'`). Nếu độ tương đồng cosine `>= 0.86`, hệ thống lấy thẳng ảnh từ Cloudflare R2/MinIO (`0s` chờ GPU, `$0` chi phí Runpod).
