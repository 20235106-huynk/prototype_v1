# 11. Luồng Sử Dụng Của Giáo Viên

> **Trạng thái**: đây là thiết kế mục tiêu, chốt hướng ngày 2026-12-22. Code **đã có bộ khung** của luồng này: bảng dữ liệu, đường dẫn API, sáu loại lần chạy và các trang web theo từng bước. Phần xử lý bên trong **chưa viết**: API trả `501`, còn worker báo `NotImplementedError` kèm mã thẻ. Việc cần làm nằm ở các thẻ `PR-FLOW-01` → `PR-FLOW-13` (backend) và `PR-FE-10` → `PR-FE-16` (web) trong [10-implementation-tasks.md](10-implementation-tasks.md). Lý do chọn hướng này ghi ở [ADR 005](decisions/005-stepwise-lecture-flow.md).
>
> Nếu tài liệu khác nói khác file này về luồng sử dụng thì theo file này.

---

## 1. Ai dùng, và dùng để làm gì

Người dùng chính là giáo viên, phần lớn ngoài 30 tuổi. Người tự học vẫn dùng được, nhưng khi phải chọn thì ta thiết kế cho giáo viên.

Họ cần trước hết một bộ slide để đứng lớp. Một phần không nhỏ còn muốn gửi video cho học sinh tự xem ở nhà. Từ đó có bốn nguyên tắc:

1. **Slide là chính, video là phần thêm.** Bài nào cũng có slide. Video chỉ làm khi giáo viên muốn, và làm từ bộ slide đã duyệt.
2. **Hỏi theo cách giáo viên nghĩ.** Họ nghĩ bằng lớp, bài và số phút, nên ta hỏi đúng những thứ đó rồi tự gợi ý số slide.
3. **Duyệt rồi mới làm phần tốn tiền.** Hình AI, giọng đọc và video đều phải chờ giáo viên đồng ý.
4. **Không làm mất công của giáo viên.** Một bước hỏng thì chỉ hỏng bước đó. Kể cả khi AI soạn lại thành công, giáo viên vẫn lấy lại được bản trước.

---

## 2. Toàn cảnh

```mermaid
flowchart TD
    A["1. Chuẩn bị\nLớp, bài, số phút, tài liệu, khoảng trang\n(0 credit)"] --> B["2. Duyệt dàn ý\nPhần, số phút, mục tiêu, trang nguồn\n(0 credit)"]
    A -. "Tạo nhanh: bỏ qua bước duyệt" .-> C
    B --> C["3. Sửa slide\nNội dung, hình, đối chiếu nguồn\n(10 credit, hình AI tính riêng)"]

    C --> D["4A. Đứng lớp\nTrình chiếu + ghi chú, tải PowerPoint\n(0 credit)"]
    C --> E["4B. Gửi học sinh\nDuyệt lời đọc, nghe thử\n(0 credit)"]
    E --> F["Dựng video\n(15 credit)"]
    F --> G["Gửi link cho học sinh"]
    D --> H["Thư viện bài giảng\nSửa tiếp hoặc nhân bản cho lớp khác"]
    G --> H
```

---

## 3. Từng bước

### Làm một lần đầu năm: nạp chương trình dạy

Mỗi trường, mỗi môn, mỗi năm dạy một khác, nên hệ thống không viết cứng chương trình nào cả. Giáo viên tự nạp chương trình của mình ở mục **Chương trình của tôi**. Bước này không bắt buộc; ai chưa nạp thì cứ gõ tay thông tin khi tạo bài.

Giáo viên có thể tải lên file phân phối chương trình hoặc kế hoạch dạy học, dán chữ vào, hoặc nhập từng bài. Với file và chữ dán, AI tách ra thành bảng gồm chủ đề, tên bài, số tiết, yêu cầu cần đạt và trang nguồn. Chỗ nào không tìm thấy trong file thì AI để trống, không tự nghĩ ra. Giáo viên xem lại bảng, sửa nếu cần, rồi bấm **Dùng chương trình này**. Bảng chưa duyệt thì chưa dùng để soạn bài được.

Từ đó, mỗi lần tạo bài chỉ cần chọn chương trình và chọn bài. Lớp, tên bài, thời lượng và yêu cầu cần đạt sẽ được điền sẵn. Các thông tin này được chép hẳn vào bài giảng, nên sau này sửa hay xóa chương trình cũng không ảnh hưởng tới bài đã soạn.

Chương trình ở chế độ riêng tư. Quản trị viên có thể mở một bản đã duyệt cho mọi người dùng chung. Cách chương trình kết hợp với gói môn học được mô tả ở [05, mục 3.3](05-document-and-lecture-pipeline.md).

### Bước 1 — Chuẩn bị

Giáo viên tải file mới hoặc chọn học liệu cũ, chọn khoảng trang cần dạy, rồi chọn bài từ chương trình đã nạp hoặc tự nhập lớp, tên bài và thời lượng. Họ chọn môn, ghi thêm yêu cầu cần đạt nếu muốn, và chọn có chừa chỗ cho hình minh họa hay không. Màu slide, độ chi tiết và ngôn ngữ nằm trong phần "Tùy chỉnh thêm", đóng sẵn. Giọng đọc và độ phân giải để tới lúc làm video mới hỏi.

Hệ thống đọc phần tài liệu đó, giữ lại hình có trong tài liệu, gợi ý số slide và cho biết chi phí dự kiến, cả phần slide lẫn phần video nếu làm thêm. Lúc này bài đang là bản nháp (`draft`), được tự lưu và chưa trừ credit nào.

**Chọn khoảng trang.** Bài cần dạy thường nằm giữa sách. Vì vậy giới hạn 30 trang tính trên khoảng giáo viên chọn, không phải 30 trang đầu file. PDF dài hơn giới hạn thì phải chọn trang rồi hệ thống mới đọc. Số in trên sách hay lệch với số trang của file, nên màn hình hiện ảnh trang đầu và trang cuối để giáo viên nhìn cho chắc. Cùng một file có thể dùng cho nhiều bài với các khoảng khác nhau. Với PPTX, khoảng trang là khoảng slide. DOCX, TXT và MD không có trang nên được đọc cả file.

**Khi tài liệu chưa đủ.** Mỗi môn có tiêu chuẩn về những gì tài liệu nên có. Bài Toán mà không có bài tập, chẳng hạn, thì hệ thống nói rõ đang thiếu gì rồi vẫn cho đi tiếp. Trang nào không đọc được cũng phải báo, không được lặng lẽ bỏ qua.

**Gợi ý số slide.** Lúc mở đầu và dạy kiến thức mới, tính khoảng 3 phút một slide. Lúc luyện tập và vận dụng, học sinh cần thời gian làm bài nên tính 5 phút một slide. Một tiết 45 phút ra khoảng 13 slide. Con số gợi ý luôn nằm trong khoảng 5–20 và giáo viên sửa được.

### Bước 2 — Duyệt dàn ý

AI đề xuất dàn ý theo khung tiết dạy của môn, thường là mở đầu, kiến thức mới, luyện tập rồi vận dụng, còn nội dung thì lấy từ tài liệu. Mỗi phần có tên, loại hoạt động, số phút, mục tiêu và trang nguồn. Giáo viên sửa, thêm, bớt, đổi thứ tự tùy ý. Hệ thống cộng tổng số phút và nhắc khi lệch với thời lượng tiết. Ưng ý thì bấm **Duyệt và soạn slide**; số credit sẽ trừ ghi ngay trên nút.

Khi có dàn ý, bài chuyển sang `outline_ready`. Chưa ưng thì có thể nhờ AI đề xuất lại, với số lần giới hạn cho mỗi bài. Dàn ý cũ chỉ bị thay khi AI đã chạy xong.

Ai vội có thể bấm **Tạo nhanh** ngay từ bước 1. Hệ thống dùng luôn dàn ý AI đề xuất và soạn slide, nhưng vẫn hỏi xác nhận chi phí trước. Tạo nhanh dừng ở slide, không tự làm video.

Giáo viên cũng có thể quay lại sửa dàn ý khi đã có slide. Slide cũ vẫn còn đó và vẫn dạy được cho tới khi họ bấm soạn lại. Lúc bấm, hệ thống cảnh báo rằng cả bộ slide sẽ được thay và phí soạn slide tính lại từ đầu. Bản cũ được giữ để khôi phục.

### Bước 3 — Sửa slide

AI viết nội dung slide và ghi chú đứng lớp (`speaker_notes`), gắn những hình đã có sẵn, rồi đối chiếu với tài liệu. Xong bước này bài ở trạng thái `slides_ready`, nghĩa là mang đi dạy được.

Giáo viên sửa chữ, thêm, xóa hoặc đổi thứ tự slide, thêm hình, mở đoạn gốc ra so, hoặc nhờ AI soạn lại riêng một slide. Mọi thay đổi được tự lưu. Lưu không tốn credit và không kéo theo việc xuất file.

**Slide có đáng tin không?** Mỗi slide mang ba thông tin riêng để cái này không che cái kia:

- `grounding_status` cho biết kết quả đối chiếu. `grounded` là khớp tài liệu. `needs_review` là có ý không tìm thấy trong tài liệu, hoặc chính bước kiểm tra bị lỗi; kiểm tra lỗi thì không được coi là đạt. Danh sách `grounding_issues` chỉ ra ý nào cần xem.
- `teacher_edited` cho biết giáo viên đã sửa nội dung. Sửa một lỗi chính tả không làm mất cảnh báo ở trên.
- `teacher_reviewed` cho biết giáo viên đã bấm **Tôi đã kiểm tra**. Chỉ nút này mới tắt được cảnh báo.

Nếu còn slide chưa kiểm tra mà giáo viên trình chiếu, tải PowerPoint hoặc dựng video thì hệ thống nhắc một lần rồi để họ quyết định.

**Lấy lại bản trước.** Trước khi AI soạn lại cả bộ hoặc một slide, hệ thống cất bản đang có. Nút **Khôi phục bản trước** đổi chỗ hai bản cho nhau, nên lỡ bấm nhầm thì bấm lần nữa là về như cũ. Bản đầu tiên của sản phẩm chỉ cất một bản.

#### Thứ tự tìm hình

Trong lúc soạn slide, hệ thống không gọi model sinh ảnh. Nó tìm hình theo thứ tự:

1. Hình trong khoảng trang giáo viên đã chọn.
2. Với Toán, Lý, Hóa: **hình vẽ từ thông số** (đồ thị, bảng biến thiên, hình phẳng và hình không gian, biểu đồ, sơ đồ lực, tia sáng qua thấu kính, mạch điện, phân tử, bảng tuần hoàn). AI lấy thông số từ tài liệu, còn code tính toán và vẽ. Miễn phí.
3. Kho hình có sẵn (khi kho đã được triển khai).

Hình vẽ từ thông số sửa được: giáo viên bấm **Sửa hình**, đổi thông số (hệ số, góc, tên điểm, trị số điện trở...) và hình vẽ lại ngay, không tốn credit. Thông số vẫn do AI điền nên có thể sai. Vì vậy hình cũng được đối chiếu với tài liệu như phần chữ, và số liệu không có trong tài liệu làm slide mang `needs_review`. Chi tiết ở [04, mục 6](04-subject-design-and-element-library.md).

Nếu không nơi nào có, slide vẫn đủ chữ và bố cục, còn chỗ đặt hình là một khung xám kèm gợi ý nên minh họa điều gì. Giáo viên có hai cách để thêm hình:

- **Tạo bằng AI**, 2 credit mỗi hình. Có thể sửa gợi ý trước khi tạo, và chọn nhiều khung để tạo một lượt. Hình AI luôn có nhãn để giáo viên nhớ kiểm tra. Ở môn có hình vẽ từ thông số (Toán, Lý, Hóa), nút này kèm lời nhắc: hình AI không có chữ chú thích và có thể sai chi tiết, không nên dùng cho sơ đồ cần chính xác.
- **Thêm hình của tôi**, miễn phí, dùng hình giáo viên tự tìm được.

Chưa thêm hình cũng không sao. Khung xám chỉ dành cho người soạn, học sinh không bao giờ thấy. Khi trình chiếu và trong video, khung được ẩn và chữ tự dàn lại. Trong file PowerPoint, nó là ô giữ chỗ hình sẵn có của phần mềm: bấm vào là chèn được, còn lúc chiếu thì không hiện.

### Bước 4A — Đứng lớp

Khi trình chiếu, học sinh thấy slide, còn giáo viên thấy thêm ghi chú và slide kế tiếp. Phòng học không có mạng thì tải file PowerPoint về; chữ trong file sửa được và ghi chú nằm ở phần Notes. Cả hai cách đều miễn phí và luôn dùng nội dung mới nhất.

Một điều cần nói rõ lúc tải: những gì sửa trong PowerPoint sẽ không quay về web. Ai định làm video thì nên sửa trên web.

### Bước 4B — Gửi học sinh

Giáo viên có thể làm video ngay sau bước 3, hoặc vài tuần sau khi đã dạy.

1. AI viết lời đọc (`narration_script`) từ phần chữ nhìn thấy trên slide đã duyệt. Đây là lời giảng đầy đủ, còn ghi chú đứng lớp chỉ là vài gợi ý ngắn.
2. Giáo viên sửa lời đọc, chọn giọng và tốc độ, rồi nghe thử từng slide. Đoạn đã nghe được giữ lại để dùng khi dựng video, và nghe lại không tính thêm lượt.
3. Hệ thống báo chi phí. Giáo viên xác nhận thì mới đọc giọng và xuất MP4.
4. Giáo viên tải file MP4 hoặc tạo link chia sẻ. Học sinh mở link là xem được, không cần tài khoản hay khai thông tin. Giáo viên tắt link lúc nào cũng được. Link luôn mở video mới nhất, nên cập nhật video xong không phải gửi lại.

#### Cập nhật video khi slide đã đổi

Video làm ra từ slide, nên slide đổi thì hệ thống tự tính xem phần nào của video bị ảnh hưởng và chỉ làm lại phần đó:

| Giáo viên thay đổi | Lời đọc | Giọng đọc | Hình video |
| :--- | :--- | :--- | :--- |
| Chữ, công thức, code của slide | Viết lại slide đó | Đọc lại slide đó | Dựng lại |
| Chỉ sửa lời đọc | Giữ bản đã sửa | Đọc lại slide đó | Dựng lại |
| Hình, màu slide | Giữ | Giữ | Dựng lại |
| Đổi thứ tự hoặc xóa slide | Giữ | Giữ | Dựng lại |
| Thêm slide | Viết mới slide đó | Đọc mới slide đó | Dựng lại |
| Đổi giọng hoặc tốc độ | Giữ | Đọc lại tất cả | Dựng lại |
| Chỉ sửa ghi chú đứng lớp | Giữ | Giữ | Không cần |

Khi giáo viên bấm **Cập nhật video**, hệ thống liệt kê các slide bị ảnh hưởng, việc sẽ làm và số credit. AI viết lại lời đọc cho những slide đó, không tính phí. Nếu lời đọc từng được giáo viên sửa tay thì AI không tự ghi đè; giáo viên chọn cho viết lại, tự sửa, hoặc xác nhận là vẫn đúng. Duyệt xong các slide này thì xác nhận dựng.

Còn slide nào có lời đọc cũ chưa xử lý thì chưa dựng được video. Nhờ vậy, video không đọc theo nội dung cũ của slide.

Hệ thống cũng không tự dựng lại mỗi khi slide đổi. Giáo viên thường sửa nhiều chỗ liền nhau, mà mỗi lần dựng đều tốn credit. File MP4 vẫn được ghép lại cả bài; cái tiết kiệm được là không phải viết và đọc lại những slide không đổi.

### Dùng lại bài cũ

Giáo viên nhân bản bài cho lớp khác hoặc năm sau mà không tốn credit. Bản mới có đủ thông tin, dàn ý và slide, nhưng không kèm video và link chia sẻ. Nếu sửa thẳng bài cũ thì slide đổi ngay, còn video giữ nguyên cho tới khi giáo viên bấm cập nhật.

---

## 4. Trạng thái và quy tắc dữ liệu

Phần này dành cho người viết code.

### 4.1. Bài giảng tách khỏi lần chạy

**Bài giảng** (`lectures`) giữ những gì thuộc về giáo viên: thông tin bài, dàn ý, slide, link chia sẻ. **Lần chạy** (`lecture_jobs`) là một lần hệ thống làm việc nền, có loại (`kind`), tiến độ, chi phí và lỗi của riêng nó.

```mermaid
stateDiagram-v2
    [*] --> draft: Tạo bài
    draft --> outline_ready: Có dàn ý
    outline_ready --> slides_ready: Soạn slide xong
    slides_ready --> slides_ready: Sửa dàn ý hoặc slide, làm video
```

Trạng thái ghi lại mốc xa nhất mà bài đã tới và không lùi. Bài đã có slide thì dù sửa hay đề xuất lại dàn ý vẫn là `slides_ready`.

Lỗi và video đều không phải trạng thái của bài. Lần chạy lỗi thì bài đứng yên ở trạng thái cũ. Muốn biết bài có video chưa thì tìm lần chạy `video` thành công gần nhất.

| `kind` | Việc làm | Chạy khi | Kết quả ghi vào |
| :--- | :--- | :--- | :--- |
| `outline` | Đề xuất dàn ý | Có học liệu | `lectures.outline_json` |
| `slides` | Soạn slide, ghi chú, gắn hình có sẵn | Dàn ý đã duyệt hoặc Tạo nhanh | `lectures.deck_json` |
| `slide_rewrite` | Soạn lại một slide | `slides_ready` | Đúng slide đó trong `lectures.deck_json` |
| `image` | Tạo hình AI cho một hoặc nhiều khung chờ | `slides_ready` | Hình của các slide đã chọn |
| `narration` | Viết lời đọc cho slide còn thiếu hoặc đã cũ | `slides_ready` | `narration_script` của các slide đó |
| `video` | Đọc giọng, dựng MP4 | Mọi slide có lời đọc và không lời đọc nào cũ | `lecture_jobs.video_key` |

Nghe thử không tính là lần chạy. Nó không tốn credit, không khóa bài, chỉ có giới hạn số lượt. Mọi giới hạn số lần đều chỉ đếm lần thành công.

### 4.2. Quy tắc

1. **Mỗi bài chỉ có một lần chạy đang hoạt động.** Yêu cầu thứ hai nhận `409`, nên bấm đúp không bị trừ tiền hai lần.
2. **Khóa sửa khi AI đang ghi nội dung.** Quy tắc này áp dụng cho mọi `kind` trừ `video`; lưu vào lúc đó nhận `409`. Khi đang dựng `video` thì vẫn sửa tay được, vì video dùng bản chụp slide từ lúc bấm nút. Các nút AI khác tạm khóa theo quy tắc 1 và phải nói rõ vì sao.
3. **Kết quả cũ chỉ bị thay khi lần chạy mới thành công.** Lỗi hoặc bị dừng thì slide và video cũ còn nguyên. Khi `slides` hoặc `slide_rewrite` thành công, bản slide cũ chuyển sang `deck_previous_json` trong cùng giao dịch.
4. **Hai tab không ghi đè nhau.** Mỗi lần lưu gửi kèm `content_version`. Số này đã cũ thì máy chủ trả `409` và giáo viên được mời tải bản mới.
5. **Phát hiện lời đọc cũ.** Mỗi lời đọc lưu kèm `narration_source_hash`, tính từ phần chữ nhìn thấy của slide lúc viết, không gồm ghi chú đứng lớp, hình và màu. Dấu vết khác đi thì slide hiện "Lời đọc cần xem lại" và chưa dựng được video.
6. **Phát hiện video cũ.** `input_hash` tính từ phần nhìn thấy, lời đọc, giọng và tùy chọn video. Khác đi thì hiện "Video đang là bản cũ". Chỉ sửa ghi chú đứng lớp thì video không bị coi là cũ. Hệ thống không tự dựng lại.
7. **Mỗi slide có `slide_id` cố định**, sắp xếp lại cũng không đổi. Hình, âm thanh và mọi phép so sánh cũ/mới đều dựa vào mã này thay vì số thứ tự.
8. **Mọi lần trừ credit đều đi qua lần chạy**, kể cả soạn lại một slide và tạo hình. Nhờ vậy chỗ nào cũng được chống bấm đúp và hoàn tiền như nhau.
9. **Lần chạy dừng được.** Khi đó trạng thái là `cancelled` và nội dung cũ giữ nguyên. Cách hoàn credit ở mục 5.

---

## 5. Chi phí

| Hành động | Credit | Ghi chú |
| :--- | :---: | :--- |
| Nạp chương trình dạy | 0 | Giới hạn số lần AI tách bảng |
| Tải học liệu, đề xuất dàn ý | 0 | Giới hạn số lần đề xuất dàn ý mỗi bài |
| Soạn slide | 10 | Trừ khi duyệt dàn ý hoặc xác nhận Tạo nhanh, chưa gồm hình AI |
| Hình từ tài liệu, từ hệ thống hoặc giáo viên tự thêm | 0 | Gồm cả hình vẽ từ thông số và mỗi lần sửa thông số |
| Hình AI | 2 mỗi hình | Chỉ trừ khi giáo viên bấm tạo; hình nào lỗi thì hoàn hình đó |
| AI soạn lại một slide | 1 | Mức tạm, xem mục 8 |
| Lưu, khôi phục bản trước, trình chiếu, tải PowerPoint, nhân bản | 0 | |
| Viết lời đọc, nghe thử | 0 | Giới hạn số lần |
| Dựng video lần đầu | 15 | |
| Cập nhật video | 2 + 1 mỗi slide phải đọc lại giọng, tối đa 15 | So với video thành công gần nhất |

Lấy một tiết 45 phút với 13 slide làm ví dụ. Bỏ ra 10 credit là có bài để dạy. Tạo thêm 3 hình AI thì thành 16. Làm cả video thì thành 31. Sau này sửa chữ ở 2 slide rồi cập nhật video sẽ tốn 2 + 2 = 4 credit.

Giáo viên thấy tổng dự kiến ngay từ bước 1, và thấy số tiền chính xác trên nút trước khi bị trừ. Lần chạy lỗi do hệ thống thì được hoàn đúng số tiền của lần chạy đó, tối đa một lần. Nếu giáo viên tự bấm **Dừng**, lần chạy còn nằm trong hàng đợi sẽ được hoàn đủ, còn đã bắt đầu thì không hoàn. Điều này phải nói rõ trước khi họ xác nhận.

---

## 6. Chờ đợi và khi có sự cố

Mọi việc của AI đều chạy nền, nên giáo viên cứ đóng trang; mở lại sẽ thấy đúng tiến độ hiện tại, đọc từ cơ sở dữ liệu. Màn hình chờ hiện thời gian dự kiến dựa trên các lần chạy cùng loại gần đây. Khi chưa đủ dữ liệu thì không hiện con số nào, thay vì đoán. Lần chạy nào cũng có nút **Dừng**, kèm số credit sẽ được hoàn.

Bản đầu chỉ báo kết quả trong danh sách bài giảng, chưa gửi email.

| Tình huống | Giáo viên thấy | Dữ liệu và credit |
| :--- | :--- | :--- |
| File hỏng hoặc không có chữ | Lý do cụ thể, mời chọn file khác | Chưa tạo bài, 0 credit |
| Tài liệu dài hơn giới hạn đọc | Mời chọn khoảng trang, tối đa 30 | Chưa đọc cho tới khi chọn |
| Không tách được bảng chương trình | Lý do, mời dán chữ hoặc nhập tay | File đã tải còn nguyên, 0 credit |
| Tài liệu thiếu phần môn học cần | Thiếu gì, ảnh hưởng hoạt động nào | Vẫn đi tiếp được |
| Thiếu credit | Số cần và số đang có | Bài giữ nguyên bước hiện tại |
| Soạn slide lỗi | Nút "Thử lại" | Dàn ý còn, hoàn tiền lần chạy |
| Thông số hình khoa học không vẽ được | Lúc soạn: khung xám kèm gợi ý. Lúc sửa: báo ô nào sai | Không làm hỏng lần soạn slide; hình cũ còn nguyên, 0 credit |
| Tạo hình lỗi | Khung xám còn nguyên, nút "Thử lại" | Hoàn đúng số hình lỗi |
| Dựng video lỗi | Nút "Thử lại" | Slide, lời đọc và video cũ còn, hoàn tiền lần chạy |
| Máy chủ dừng đột ngột | Báo lỗi trong khoảng nửa giờ | Tự thu hồi lần chạy và hoàn tiền (`PR-CORE-05`) |
| Link chia sẻ đã tắt | Học sinh thấy "Link không còn hoạt động" | Video của giáo viên không bị xóa |

---

## 7. Phạm vi bản đầu

Bản đầu có đủ các bước ở mục 3: nạp chương trình dạy, chọn khoảng trang, duyệt dàn ý, sửa slide với hình gốc, hình khoa học vẽ từ thông số và khung chờ hình, đối chiếu nguồn, khôi phục bản trước, trình chiếu kèm ghi chú, tải PowerPoint, làm video, chia sẻ link và nhân bản bài.

Những thứ sau để lại cho sau, vì thiếu chúng giáo viên vẫn đi hết được luồng chính:

- Tạo gói môn học hoàn toàn mới bằng AI. Phần đã có trong code vẫn giữ, nhưng đặt ở chỗ phụ. Việc sửa tiêu chuẩn từ gói có sẵn thì thuộc bản đầu.
- Kho Visual Element và `SlideElement` theo môn ([spec/04](04-subject-design-and-element-library.md)).
- Tùy chỉnh hiệu ứng video chi tiết.
- Nâng cấp file PowerPoint cũ mà giữ nguyên bố cục. Hiện chỉ lấy chữ, ghi chú và hình làm học liệu.
- Đưa bản sửa trong PowerPoint trở lại web.
- Ghép nhiều học liệu vào một bài. Bản đầu mỗi bài dùng một học liệu.
- Lịch sử nhiều phiên bản slide.
- Giao bài, chấm điểm và thống kê học sinh xem.
- Giọng đọc của chính giáo viên.

---

## 8. Điểm còn mở

Mấy con số dưới đây chỉ là mức tạm để có cái mà làm tiếp. Hãy đặt chúng thành biến cấu hình, đừng viết cứng.

| Câu hỏi | Đề xuất tạm |
| :--- | :--- |
| Có miễn phí vài lần cập nhật video đầu không? | Không, vì phí theo phần thay đổi đã thấp |
| Số lần miễn phí mỗi bài | Dàn ý 5; viết lời đọc toàn bài 3 (viết lại phần bị ảnh hưởng không tính); nghe thử = số slide + 10 |
| Phí nhờ AI soạn lại một slide | 1 credit |
| Hạn của link chia sẻ | Không hết hạn cho tới khi giáo viên tắt |
| Số lần AI tách bảng chương trình | 5 lần mỗi ngày cho một tài khoản |

Ngoài ra còn vài điều ta đang đoán về giáo viên. Trước khi làm `PR-FLOW-03` và các thẻ web từ `PR-FE-10`, nên mang bản vẽ màn hình đi hỏi 3–5 người, vì câu trả lời có thể làm thay đổi cả bước 1 và bước 2:

- Họ bắt đầu soạn từ tài liệu hay từ bài cũ?
- Họ có thật sự đọc dàn ý trước khi duyệt không?
- Vào lớp, họ mang file PowerPoint hay mở web?
- Họ gửi video cho học sinh qua kênh nào?
- Chương trình dạy của họ đang ở dạng file nào, và họ có sẵn lòng nạp vào không?
