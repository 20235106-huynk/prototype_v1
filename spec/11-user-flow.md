# 11. Luồng Sử Dụng Của Giáo Viên

> **Trạng thái** (2026-12-29): Đã có đủ các màn hình ở mục 3, gồm trình sửa lời đọc theo cảnh và phần chỉnh cách đọc (`PR-FE-18`, `PR-FE-19`); màn hình Video cũ đã tách thành Lời đọc và Video. Chưa ai nghe thử giọng thật với lời đọc viết theo chính tả chuẩn, cũng như chỗ nối giữa các câu. Phần còn lại: backend đã chạy từ tạo bài, dàn ý, soạn và sửa slide, vẽ hình khoa học, tạo hình AI tới tải PowerPoint, viết lời đọc, dựng và cập nhật video. Link chia sẻ đã có API và trang xem cho học sinh (chưa thử trên điện thoại thật). Web mới có bản cơ bản của từng bước, hoàn thiện ở `PR-FE-10` → `PR-FE-17`. Mới kiểm thử với LLM giả; nghiệm thu với model thật ở `PR-AI-06`. Các thẻ nằm trong [10-implementation-tasks.md](10-implementation-tasks.md). Lý do chọn hướng này ghi ở [ADR 005](decisions/005-stepwise-lecture-flow.md).
>
> Nếu tài liệu khác nói khác file này về luồng sử dụng thì theo file này.

---

## 1. Ai dùng, và dùng để làm gì

Người dùng chính là giáo viên, phần lớn ngoài 30 tuổi. Người tự học vẫn dùng được, nhưng khi phải chọn thì ta thiết kế cho giáo viên.

Họ cần trước hết một bộ slide để đứng lớp. Một phần không nhỏ còn muốn gửi video cho học sinh tự xem ở nhà. Từ đó có bốn nguyên tắc:

1. **Slide là chính, video là phần thêm.** Bài nào cũng có slide. Video chỉ làm khi giáo viên muốn, và làm từ bộ slide đã duyệt.
2. **Hỏi theo cách giáo viên nghĩ.** Họ nghĩ bằng lớp, bài và số phút, nên ta hỏi đúng những thứ đó, còn số slide để nội dung bài quyết định.
3. **Duyệt rồi mới làm phần tốn tiền.** Hình AI, giọng đọc và video đều phải chờ giáo viên đồng ý.
4. **Không làm mất công của giáo viên.** Một bước hỏng thì chỉ hỏng bước đó. Kể cả khi AI soạn lại thành công, giáo viên vẫn lấy lại được bản trước mà không mất những chỗ vừa tự sửa ở các slide khác.

---

## 2. Toàn cảnh

Mỗi bài giảng có bốn màn hình, chuyển qua lại bằng bốn thẻ ở đầu trang:

| Màn hình | Để làm gì | Mở được khi |
| :--- | :--- | :--- |
| **1. Tài liệu** | Tải tài liệu, chọn khoảng trang, nhập thông tin tiết dạy | Luôn mở được |
| **2. Slide** | Duyệt dàn ý, soạn và sửa slide, đứng lớp, tải PowerPoint | Đã lưu bài nháp |
| **3. Lời đọc** | Sửa lời đọc từng cảnh, chỉnh cách đọc, chọn giọng, nghe từng câu | Bài đã có slide (`slides_ready`) |
| **4. Video** | Chọn độ nét, hiệu ứng, phụ đề, làm video, tải về, gửi link | Bài đã có slide (`slides_ready`) |

```mermaid
flowchart TD
    subgraph S1["Màn hình 1: Tài liệu"]
        A["Tài liệu, khoảng trang, lớp, bài, số phút\n(0 credit, tự lưu bản nháp)"]
    end
    subgraph S2["Màn hình 2: Slide"]
        B["Duyệt dàn ý\n(miễn phí trong hạn mức ngày)"] --> C["Sửa slide\n(soạn 10 credit, hình AI tính riêng)"]
        C --> D["Đứng lớp, tải PowerPoint\n(0 credit)"]
    end
    subgraph S3["Màn hình 3: Lời đọc"]
        E["Sửa lời đọc, chỉnh cách đọc, nghe từng câu\n(miễn phí trong hạn mức ngày)"]
    end
    subgraph S4["Màn hình 4: Video"]
        F["Làm video\n(15 credit, cập nhật tính phần đổi)"]
        F --> G["Tải MP4, gửi link cho học sinh"]
    end
    A --> B
    A -. "Bỏ chọn duyệt dàn ý: thu 10 credit, soạn slide luôn" .-> C
    C --> E
    E --> F
    D --> H["Thư viện bài giảng\nSửa tiếp hoặc nhân bản cho lớp khác"]
    G --> H
```

**Quy tắc chung của bốn màn hình**

- Mỗi màn hình có địa chỉ riêng, nên tải lại trang hay bấm nút Quay lại của trình duyệt vẫn đúng chỗ. Mở bài từ thư viện thì vào màn hình Tài liệu nếu bài còn là bản nháp, các trường hợp khác vào màn hình Slide.
- Màn hình chưa mở được thì thẻ bị khóa và nói rõ còn thiếu gì.
- Màn hình Slide và Lời đọc dùng chung một khung: danh sách bên trái, nội dung ở giữa, phần chỉnh bên phải. Màn hình Video chỉ có hai cột: video và phần tùy chọn, chia sẻ. Trên màn hình hẹp, cột phải thu thành ngăn kéo.
- Việc tốn credit luôn ghi số credit ngay trên nút.

Tài liệu khác và các thẻ cũ còn gọi theo bước: bước 1 là màn hình Tài liệu; bước 2, 3 và 4A nằm trong màn hình Slide; bước 4B là hai màn hình Lời đọc và Video.

---

## 3. Từng màn hình

### Làm một lần đầu năm: nạp chương trình dạy

Mỗi trường, mỗi môn, mỗi năm dạy một khác, nên hệ thống không viết cứng chương trình nào cả. Giáo viên tự nạp chương trình của mình ở mục **Chương trình của tôi**. Bước này không bắt buộc; ai chưa nạp thì cứ gõ tay thông tin khi tạo bài.

Giáo viên có thể tải lên file phân phối chương trình hoặc kế hoạch dạy học (`.xlsx`, `.docx`, `.pdf`, `.txt`, `.md`), dán chữ vào, hoặc nhập từng bài. Với file và chữ dán, AI tách ra thành bảng gồm chủ đề, tên bài, số tiết, yêu cầu cần đạt và trang nguồn; file dài cả năm học được tách theo từng chặng để không bị cắt cụt các bài cuối năm. Chỗ nào không tìm thấy trong file thì AI để trống, không tự nghĩ ra. Giáo viên xem lại bảng, sửa nếu cần, rồi bấm **Dùng chương trình này**. Bảng chưa duyệt thì chưa dùng để soạn bài được.

Từ đó, mỗi lần tạo bài chỉ cần chọn chương trình và chọn bài. Lớp, tên bài, thời lượng (tự quy đổi từ số tiết theo mức mặc định 45 phút/tiết, sửa được), yêu cầu cần đạt và khoảng trang gợi ý (nếu bảng có cột trang nguồn) sẽ được điền sẵn. Các thông tin này được chép hẳn vào bài giảng, nên sau này sửa hay xóa chương trình cũng không ảnh hưởng tới bài đã soạn.

Chương trình ở chế độ riêng tư. Quản trị viên có thể mở một bản đã duyệt cho mọi người dùng chung. Cách chương trình kết hợp với gói môn học được mô tả ở [05, mục 3.3](05-document-and-lecture-pipeline.md).

### Màn hình 1: Tài liệu

Một trang vừa khung màn hình, ba cột: danh sách trang bên trái (ẩn khi file không chia trang), trang sách và khoảng trang ở giữa, kế hoạch dạy và cài đặt slide bên phải. Thanh dưới cùng có ô chọn **Duyệt dàn ý trước khi soạn slide** (mặc định chọn) và một nút **Tạo slide**, có phí thì ghi ngay trên nút (bài đã có slide thì là **Tạo lại slide**).

Giáo viên tải tài liệu mới hoặc chọn học liệu cũ, chọn khoảng trang cần dạy, rồi chọn bài từ chương trình đã nạp hoặc tự nhập lớp, tên bài và thời lượng. Với **ảnh chụp trang sách bằng điện thoại**, giáo viên có thể chọn nhiều ảnh một lượt (tối đa 30 ảnh, tổng dung lượng không quá 25 MB); hệ thống tự gom theo thứ tự thành một học liệu nhiều trang để không phải ghép PDF bên ngoài.

Tiếp theo, giáo viên chọn gói môn học — gồm môn **Toán** (`math`, 4 loại tiết và 3 tùy chọn riêng), **Ngữ văn** (`literature`, 5 loại tiết, 3 tùy chọn riêng và 2 khối slide riêng), **7 gói môn học mặc định** cũ (Tổng quát; Toán – Lý – Hóa – Kỹ thuật; Sinh học – Địa lý – KHTN; CNTT & Lập trình; Ngữ văn – Lịch sử; Kinh tế – Xã hội – Pháp luật – Quản trị; Ngoại ngữ) hoặc bản riêng đã tùy chỉnh — chọn **sức học** của lớp (cần củng cố, đại trà, khá giỏi), ghi thêm yêu cầu cần đạt nếu muốn, dặn thêm cho AI, và chọn có chừa chỗ cho hình minh họa hay không. Nếu gói môn có khai báo loại tiết và tùy chọn riêng, giáo viên có thể chọn **loại tiết**, chia lại **số phút từng hoạt động** và bật/tắt **tùy chọn của môn**; đổi môn hoặc đổi loại tiết thì phần không còn hợp được dọn sạch, đổi thời lượng thì số phút từng hoạt động tự chia lại theo tỷ lệ cũ. Màu slide, độ chi tiết, số slide và ngôn ngữ nằm ở phần "Slide" trong cùng cột. Giọng đọc và độ phân giải để tới lúc làm video mới hỏi.

Bài nháp (`draft`) được tạo và tự lưu sớm ngay cả khi chưa chọn xong học liệu hoặc khi file PDF scan dài đang chờ đọc OCR ở nền (`processing`), nên giáo viên đóng trang rồi mở lại vẫn thấy nguyên thông tin đã nhập và tiến độ đọc tài liệu. Lúc này chưa trừ credit nào. Giáo viên vẫn đổi được học liệu và khoảng trang ở màn hình này; học liệu có thể là file mới tải lên hoặc chọn lại từ 50 tài liệu mới nhất đã tải; nếu đổi sau khi đã có dàn ý hoặc slide thì nội dung cũ vẫn giữ nguyên kèm thông báo cần cập nhật phần sau.

**Chọn khoảng trang.** Bài cần dạy thường nằm giữa sách. Vì vậy giới hạn 30 trang tính trên khoảng giáo viên chọn, không phải 30 trang đầu file. PDF dài hơn giới hạn thì phải chọn trang rồi hệ thống mới đọc. Số in trên sách hay lệch với số trang của file, nên màn hình hiện ảnh trang đầu và trang cuối để giáo viên nhìn cho chắc. Cùng một file có thể dùng cho nhiều bài với các khoảng khác nhau; khi đọc nối thêm khoảng trang mới, hệ thống giữ tiêu đề mục liền trước để trang đầu khoảng mới không mất ngữ cảnh chương mục. Với PPTX là khoảng slide, với bộ ảnh chụp là khoảng ảnh. DOCX, TXT và MD không có trang nên được đọc cả file.

**Khi tài liệu chưa đủ.** Mỗi môn có tiêu chuẩn về những gì tài liệu nên có. Bài Toán mà không có bài tập, chẳng hạn, thì hệ thống nói rõ đang thiếu gì rồi vẫn cho đi tiếp. Trang nào không đọc được cũng phải báo, không được lặng lẽ bỏ qua.

**Số slide.** Không định trước. AI xây bài như giáo viên soạn tay: viết vài slide, nhìn lại, viết tiếp tới khi từng phần đã đủ giải thích, ví dụ và câu hỏi, cuối cùng đọc lại cả bài để tinh chỉnh. Lời giải nhiều bước không vừa một slide thì được tách thành vài slide liền nhau để chữ vẫn đủ lớn. Vì vậy số slide theo độ dài và độ khó của bài. Số phút chỉ dùng để nhắc AI vừa sức và cảnh báo khi phần giảng có nhiều hơn khoảng một slide mỗi phút. Giáo viên muốn đúng một số slide thì tự nhập, lúc đó AI soạn theo số này. `MAX_DECK_SLIDES` (ban đầu 60) chỉ là trần an toàn để chặn chi phí bất thường.

Khi bấm **Tạo slide** và ô duyệt dàn ý đang chọn, hệ thống lưu thông tin, chuyển sang màn hình Slide và **bắt đầu đề xuất dàn ý ngay** khi tài liệu đã sẵn sàng (không bắt bấm thêm lần nữa). Dàn ý luôn do AI viết từ tài liệu; giáo viên sửa, thêm, xóa, đổi thứ tự các phần rồi duyệt.

### Màn hình 2: Slide

Khi bài chưa có slide, màn hình này hiện dàn ý để duyệt. Soạn xong thì chuyển thành trình sửa slide, còn dàn ý mở lại bằng mục **Xem dàn ý** trong menu **Khác**.

#### Duyệt dàn ý

AI đề xuất dàn ý theo khung tiết dạy của môn, thường là mở đầu, kiến thức mới, luyện tập rồi vận dụng, còn nội dung thì lấy từ tài liệu. Mỗi phần có tên, loại hoạt động, số phút, mục tiêu và trang nguồn. Giáo viên sửa, thêm, bớt, đổi thứ tự tùy ý. Hệ thống cộng tổng số phút và nhắc khi lệch với thời lượng tiết. Ưng ý thì bấm **Duyệt và soạn slide**; số credit sẽ trừ ghi ngay trên nút.

Khi có dàn ý, bài chuyển sang `outline_ready`. Chưa ưng thì có thể nhờ AI đề xuất lại: miễn phí trong hạn mức mỗi ngày của tài khoản, hết lượt miễn phí trong ngày vẫn chạy tiếp được với 1 credit mỗi lần (có hỏi xác nhận trước). Dàn ý cũ chỉ bị thay khi AI đã chạy xong.

Ai vội có thể **bỏ chọn ô duyệt dàn ý** rồi bấm **Tạo slide** (trong tài liệu và code gọi là *Tạo nhanh*). Hệ thống hiện hộp xác nhận chi phí **trước** khi chạy (bấm hủy thì giữ nguyên màn hình, không tạo lần chạy). Khi đồng ý, hệ thống **thu luôn 10 credit ngay từ đầu** và chạy liền một mạch lên dàn ý rồi soạn slide trong cùng một lần chạy; nếu gặp lỗi ở bất kỳ chặng nào thì hoàn đủ 10 credit. Tạo nhanh dừng ở slide, không tự làm video.

Giáo viên cũng có thể quay lại sửa màn hình Tài liệu hoặc sửa dàn ý khi đã có slide:
- Nếu sửa thông tin tiết dạy hoặc khoảng trang ở màn hình Tài liệu rồi lưu lại, màn hình Slide hiện nhắc **"Thông tin tiết dạy đã đổi, dàn ý có thể cần cập nhật"** (`outline_outdated`).
- Nếu sửa và lưu dàn ý mới mà chưa bấm soạn lại slide, bộ slide cũ vẫn còn đó và vẫn dạy được, nhưng màn hình Slide hiện rõ cảnh báo **"Dàn ý đã thay đổi nhưng chưa cập nhật vào slide"** (`slides_outdated`) để giáo viên không mang nhầm bản cũ đi dạy. Khi họ bấm **Duyệt và soạn slide**, hệ thống cảnh báo cả bộ slide sẽ được thay, tính phí lại từ đầu và cất bộ cũ để khôi phục.

#### Sửa slide

Trình sửa có ba cột, trên máy tính vừa khít cửa sổ nên trang không cuộn. Trên máy tính, hai cột bên của màn hình Slide, Lời đọc và cột phải của màn hình Video đóng mở được bằng tay nắm ở mép; các màn hình dùng chung kích thước cột và trạng thái đóng mở, trình duyệt nhớ cho lần sau.

- **Trái**: hình thu nhỏ của các slide; bấm để chọn, kéo để đổi thứ tự. Slide đang chọn có nút ba chấm chứa các việc của riêng slide: AI soạn lại, nhân bản, đổi chỗ, khôi phục bản trước, xóa. Cuối cột là nút **Thêm slide**.
- **Giữa**: slide đang chọn, phía trên chỉ có ba menu **Thêm** (ý, công thức, hình, khối...), **Bố cục** và **Khác** (việc của cả bộ slide), phía dưới là ô **Ghi chú đứng lớp**. Mỗi lúc chỉ hiện một thông báo, việc gấp hơn hiện trước: xung đột, lỗi lưu, lỗi thao tác, AI đang xử lý, nội dung bị bố cục ẩn, cần kiểm tra, nhiều chữ quá, dàn ý đã đổi, slide còn thiếu.
- **Phải**: phần chỉnh của thứ đang chọn, không có tab. Bấm vào hình thì hiện phần hình ảnh, bấm vào khối chuyên môn thì hiện các ô của khối đó; chưa chọn gì thì là phần chung của slide: màu của cả bộ slide, nội dung đang bị bố cục ẩn, trang nguồn và mức nhận thức (trong mục **Nâng cao**).

**Bố cục** chọn bằng tám hình minh họa. Đổi giữa **Hai cột** và bố cục khác thì các ý tự chia đôi hoặc gộp lại, trừ khi chỗ đến đã có chữ hoặc gộp lại quá 8 ý. Bố cục mới không hiện hết nội dung thì có thông báo ghi rõ phần nào, kèm nút **Quay lại bố cục cũ**; nội dung bị ẩn vẫn được giữ. **Xóa khối** chạy ngay không hỏi, thông báo hiện ra có nút **Hoàn tác**.

Chữ được sửa **ngay trên slide**: bấm vào chữ là gõ. Trong danh sách ý, Enter thêm ý mới, Backspace ở đầu dòng nối lên dòng trên, dán nhiều dòng thì thành nhiều ý; khi con trỏ ở trong một ý, hàng nút phía trên slide đổi thành thêm ý, đưa lên, đưa xuống và xóa. Bấm vào công thức thì mở ô LaTeX ngay cạnh, có nút chèn ký hiệu hay dùng (phân số, căn, số mũ...), slide vẽ lại theo từng phím gõ. Chữ trong khối chuyên môn cũng sửa như vậy.

Trên màn hình hẹp hơn 1024px, ba menu nằm ở đáy màn hình. Chạm vào chữ hoặc công thức thì mở một khay gõ chữ cỡ 16px ngay trên bàn phím, slide phía trên đổi theo từng phím; bấm **Xong** để đóng. Các phần chỉnh khác mở thành tấm trượt từ dưới lên.

AI viết nội dung slide và ghi chú đứng lớp (`speaker_notes`), gắn những hình đã có sẵn, rồi đối chiếu với tài liệu. Soạn xong, bài ở trạng thái `slides_ready`, nghĩa là mang đi dạy được.

Giáo viên sửa chữ, thêm, xóa hoặc đổi thứ tự slide (tối đa `MAX_DECK_SLIDES` slide mỗi bài), thêm hoặc gỡ hình, mở đoạn gốc ra so, hoặc nhờ AI soạn lại riêng một slide. Mọi thay đổi được tự lưu và lùi lại được bằng nút **Hoàn tác** hoặc Ctrl/Cmd+Z, tối đa 40 bước, tính từ lúc mở bài. Hoàn tác không đụng tới hình, tiếng, kết quả AI vừa viết hay slide AI đang xử lý; slide đã xóa và đã lưu thì lấy lại được chữ, không lấy lại được hình. Lưu không tốn credit và không kéo theo việc xuất file. Khi đang tạo hình AI hoặc nhờ AI soạn lại một slide lẻ, hệ thống **chỉ khóa đúng những slide đang xử lý**, các slide còn lại vẫn gõ sửa bình thường.

**Slide có đáng tin không?** Mỗi slide mang ba thông tin riêng để cái này không che cái kia:

- `grounding_status` cho biết nguồn gốc và kết quả đối chiếu:
  - `grounded` là slide do AI soạn và khớp tài liệu.
  - `needs_review` là có ý không tìm thấy trong tài liệu, hoặc chính bước kiểm tra bị lỗi; kiểm tra lỗi thì không được coi là đạt. Danh sách `grounding_issues` chỉ ra ý nào cần xem.
  - `manual` là slide do chính giáo viên tự thêm mới bằng tay; không hiện cảnh báo kiểm tra nguồn.
- `teacher_edited` cho biết giáo viên đã sửa nội dung. Sửa một lỗi chính tả trên slide `needs_review` không làm mất cảnh báo ở trên.
- `teacher_reviewed` cho biết giáo viên đã bấm **Tôi đã kiểm tra**. Chỉ nút này mới tắt được cảnh báo `needs_review`. Khi đã bật, trạng thái này được giữ qua các lần giáo viên tự gõ sửa tiếp và chỉ đặt lại về `false` nếu giáo viên nhờ **AI soạn lại slide đó**.

Nếu còn slide `needs_review` chưa được bấm kiểm tra mà giáo viên trình chiếu, tải PowerPoint hoặc dựng video thì hệ thống nhắc một lần rồi để họ quyết định.

**Lấy lại bản trước (hai cấp tách biệt).** Hệ thống tách riêng bản lưu của cả bộ slide và bản lưu của từng slide lẻ để thao tác nhỏ không làm mất bản lớn:
- Trước khi AI soạn lại **cả bộ slide** (`slides`), hệ thống cất bộ đang có vào `deck_previous_json`. Nút **Khôi phục bộ slide trước** đổi chỗ hai bộ cho nhau.
- Trước khi AI soạn lại **riêng một slide** (`slide_rewrite`), hệ thống chỉ cất nội dung cũ của slide đó vào trường `previous_slide` ngay trên slide ấy. Bấm AI soạn lại thì hệ thống hỏi lại kèm số credit. Mục **Khôi phục bản trước của slide** đổi chỗ hai phiên bản của riêng slide đó, không đụng tới `deck_previous_json` và không làm mất chữ giáo viên vừa sửa tay ở các slide khác.

#### Thứ tự tìm hình

Trong lúc soạn slide, hệ thống không gọi model sinh ảnh. Nó tìm hình theo thứ tự:

1. Hình trong khoảng trang giáo viên đã chọn.
2. Với gói Toán – Lý – Hóa – Kỹ thuật (hoặc gói riêng có bật `figure_kinds`): **hình vẽ từ thông số** (đồ thị, bảng biến thiên, hình phẳng và hình không gian, biểu đồ, sơ đồ lực, tia sáng qua thấu kính, mạch điện, phân tử, bảng tuần hoàn). AI lấy thông số từ tài liệu, còn code tính toán và vẽ. Miễn phí.
3. Kho hình có sẵn (khi kho đã được triển khai).

Hình vẽ từ thông số sửa được: giáo viên bấm **Sửa hình**, đổi thông số (hệ số, góc, tên điểm, trị số điện trở...) và hình vẽ lại ngay, không tốn credit. Thông số vẫn do AI điền nên có thể sai. Vì vậy hình cũng được đối chiếu với tài liệu như phần chữ, và số liệu không có trong tài liệu làm slide mang `needs_review`. Chi tiết ở [04, mục 6](04-subject-design-and-element-library.md).

Nếu không nơi nào có, slide vẫn đủ chữ và bố cục, còn chỗ đặt hình là một khung xám kèm gợi ý nên minh họa điều gì. Giáo viên có thể:

- **Tạo bằng AI**, 2 credit mỗi hình. Có thể sửa gợi ý trước khi tạo, và chọn nhiều khung để tạo một lượt. Trước khi bấm tạo, giao diện báo rõ hai điều: (1) đây là hình minh họa không chữ, luôn gắn nhãn `Hình AI` trong trình sửa để giáo viên kiểm tra (ở môn có hình vẽ từ thông số thì nhắc thêm không nên dùng hình AI cho sơ đồ cần số liệu chính xác), và (2) **hình tạo ra sẽ được lưu vào kho hình chung của môn học** (ẩn câu gợi ý và người tạo) để các bài giảng sau dùng lại. Khi máy chủ tắt tính năng này (`IMAGE_GEN_ENABLED=false`), lựa chọn này được ẩn khỏi giao diện; giáo viên vẫn tự thêm hình hoặc gỡ hình bình thường.
- **Thêm hình của tôi**, miễn phí, dùng hình giáo viên tự tìm hoặc ảnh chụp riêng của trường lớp; hình này luôn riêng tư, không đưa vào kho chung.
- **Gỡ hình**, miễn phí, có hỏi lại vì Hoàn tác không lấy lại được hình; xóa hình đang gắn trên slide (kể cả hình trích nhầm từ tài liệu gốc) để trả về khung chờ hình.

Bố cục **Mở đầu** (`title`) và **Hai cột** (`two_column`) không có chỗ đặt hình. Ở hai bố cục này, giao diện khóa nút tạo và thêm hình, kèm lời nhắc đổi bố cục; máy chủ cũng từ chối và không trừ credit. Slide đang có hình mà chuyển sang hai bố cục này thì hình được giữ lại, đổi về bố cục khác là hiện lại, và vẫn gỡ được.

Chưa thêm hình cũng không sao. Khung xám chỉ dành cho người soạn, học sinh không bao giờ thấy. Khi trình chiếu và trong video, khung được ẩn và chữ tự dàn lại; riêng slide dùng bố cục ưu tiên hình lớn (`visual_focus`) mà không có hình sẽ tự dàn các ô giải thích thành thẻ nội dung cân đối để trang chiếu không bị trống. Trong file PowerPoint, khung chờ là ô giữ chỗ hình sẵn có của phần mềm: bấm vào là chèn được, còn lúc chiếu thì không hiện.

#### Đứng lớp

Thanh trên cùng giống hệt nhau ở cả bốn màn hình: tên bài, bốn thẻ, nút **Đứng lớp** (khi đã có slide), credit và tài khoản. **Hoàn tác** và **Tải PowerPoint** chỉ dùng cho slide nên nằm ở hàng công cụ phía trên slide; trên màn hình hẹp, tải PowerPoint nằm trong menu **Khác**.

Khi trình chiếu trên web, học sinh thấy slide toàn màn hình, còn cửa sổ của giáo viên thấy thêm ghi chú, đồng hồ và slide kế tiếp (chế độ một màn hình phản chiếu thì không bao giờ hiện ghi chú). Slide có câu hỏi trắc nghiệm thì đáp án được giấu cho tới khi giáo viên bấm **Hiện đáp án** (hoặc phím `A`); chuyển sang slide khác thì đáp án tự giấu lại. Phòng học không có mạng thì tải file PowerPoint về. Cả hai cách đều miễn phí và luôn dùng nội dung mới nhất.

Trong file PowerPoint tải về, tiêu đề, chữ, danh sách ý, hộp code và ghi chú ở phần Notes đều là văn bản sửa trực tiếp được; riêng **công thức Toán và hình khoa học vẽ từ thông số** được nhúng thành **ảnh PNG sắc nét** (kèm mã gốc công thức trong phần Notes) để hiển thị chuẩn trên mọi máy tính phòng học mà không lỗi font (công thức dùng cú pháp chưa vẽ được, như `\begin{cases}`, thì hiện nguyên mã LaTeX dạng chữ). Chú thích hiện khi trỏ vào nút tải cần nói rõ: muốn sửa công thức, sửa thông số hình khoa học, hoặc định làm video sau đó thì nên sửa trên web, vì những gì sửa trong PowerPoint sẽ không quay về web.

### Màn hình 3: Lời đọc

Giáo viên có thể làm video ngay sau khi có slide, hoặc vài tuần sau khi đã dạy. Mỗi slide là một **cảnh**. Người chưa từng dựng phim cũng dùng được, vì chỉ cần sửa chữ và bấm nghe.

- **Trái**: danh sách cảnh, mỗi cảnh có hình thu nhỏ, thời lượng và nhãn nhắc nếu còn việc phải xem.
- **Giữa**: slide của cảnh đang chọn, đứng yên, không có nút phát hay thanh tua (xem trước cả video ở màn hình Video); bên dưới là khung lời đọc của cảnh đang chọn, chia theo từng câu. Câu đã có giọng có vạch đậm, câu mới hoặc vừa sửa có vạch nhạt. Mỗi câu có nút nghe và nút **Đọc lại câu này**. Cuối khung là **Cách đọc**, **Cho AI viết lại**, số ký tự, thời lượng và nút **Nghe cả cảnh**. Nghe cả cảnh thì câu đang đọc được tô nền; bấm lại để dừng. Số lượt nghe thử miễn phí chỉ hiện khi còn từ 5 lượt trở xuống.
- **Phải**: phần chỉnh riêng cảnh này (nghỉ sau khi đọc, hiện trong video) và giọng, tốc độ đọc của cả bài.
- **Việc chính**: nút **Viết lời đọc** khi còn slide thiếu lời; đủ rồi thì là **Tiếp tục đến Video** (tự lưu chữ đang sửa).

Từ lời đọc tới video gửi học sinh, các việc đi theo thứ tự (hai việc đầu ở màn hình Lời đọc, hai việc sau ở màn hình Video):

1. AI viết lời đọc (`narration_script`) từ phần chữ và thông số hình khoa học trên bộ slide đã duyệt. Đây là lời giảng đầy đủ, còn ghi chú đứng lớp chỉ là vài gợi ý ngắn.
2. Giáo viên sửa lời đọc, chọn giọng và tốc độ, chỉnh cách đọc của từ khó, rồi nghe thử từng câu hoặc cả cảnh. Câu đã nghe được giữ lại và video dùng đúng câu đó; nghe lại không tính thêm lượt. Viết lời đọc và nghe thử miễn phí trong hạn mức mỗi ngày của tài khoản; vượt hạn mức ngày vẫn chạy tiếp được với 1 credit.
3. Giáo viên sang màn hình Video, chọn độ nét, hiệu ứng, phụ đề rồi bấm **Làm video**. Nút ghi sẵn số credit; xác nhận thì hệ thống mới đọc giọng và xuất MP4.
4. Giáo viên tải file MP4 hoặc tạo link chia sẻ. Học sinh mở link là xem được ngay trên điện thoại (kể cả trong trình duyệt của Zalo), không cần tài khoản hay khai thông tin; trình phát có sẵn **mục lục chuyển nhanh tới từng phần/slide** và nút chỉnh **tốc độ phát (`0.75x`–`1.5x`)** để tiện ôn bài. Giáo viên tắt link lúc nào cũng được. Link luôn mở video mới nhất, nên cập nhật video xong không phải gửi lại.

#### Giọng đọc theo từng câu

- Giọng được lưu theo **từng câu**. Sửa một câu thì chỉ câu đó cần đọc lại, các câu khác trong cảnh giữ nguyên. Câu dưới 30 ký tự được ghép với câu bên cạnh, vì máy dễ đọc sai câu quá ngắn.
- **Nghe cả cảnh** chỉ đọc những câu chưa có giọng rồi nối với các câu đã có.
- **Đọc lại câu này** tạo giọng mới dù chữ không đổi, dùng khi câu nghe chưa ổn. Bản mới thay bản cũ ở slide này, và video đã dựng thành bản cũ.
- Mỗi lần bấm mà phải đọc mới tính **một lượt nghe thử**, dù là một câu hay cả cảnh. Nghe lại câu đã có, hoặc nối các câu đã có thành cả cảnh, không tính lượt.
- Câu đọc lại có thể lệch nhẹ về âm lượng hoặc ngữ điệu so với các câu bên cạnh, nên giáo viên nên nghe lại cả cảnh.

#### Lời đọc, phụ đề và cách đọc

Lời đọc luôn viết theo **chính tả chuẩn**: `20%`, `CO₂`, `a² + b² = c²`, "Python". AI không viết phiên âm vào lời đọc, và phụ đề hiện đúng phần chữ chuẩn này. Từ nào máy đọc sai hoặc khó đọc thì giáo viên chỉnh ở **Cách đọc**, phần này chỉ đưa cho máy đọc.

- Giáo viên nghe thử, thấy từ nào đọc sai thì chọn từ đó trong lời đọc rồi bấm **Cách đọc**. Hệ thống không tô sẵn từ và không gợi ý cách đọc.
- Ở ô **Cách đọc**, giáo viên gõ cách đọc (ví dụ "thylakoid" đọc là "thai-la-cô-ít"), bấm **Nghe thử** để nghe câu chứa từ đó, rồi **Lưu**. Nghe thử được cả khi chưa lưu.
- Cách đọc lưu theo **tài khoản** và dùng cho mọi bài của giáo viên đó. Giáo viên xem, sửa và xóa cả danh sách ở mục **Cách đọc của tôi**. Lưu và sửa danh sách không tốn credit; nghe thử tính vào hạn mức nghe thử trong ngày.
- Mục viết hoa toàn bộ (như "ATP") chỉ khớp đúng chữ hoa. Các mục khác không phân biệt hoa thường. Mục nào cũng chỉ khớp trọn từ hoặc trọn cụm từ.
- Để sau: tô sẵn các từ dễ đọc sai, gợi ý cách đọc và nhắc số từ chưa kiểm tra cạnh nút **Làm video**.

#### Xem trước và chỉnh cảnh

- **Xem trước** nằm ở màn hình Video, chạy ngay trên trang, không xuất file và không tốn credit. Cảnh đã có giọng thì phát giọng thật. Cảnh chưa có thì chạy không tiếng theo thời lượng ước tính và có dòng nhắc; hệ thống không tự đọc cả bài, để khỏi dùng hết lượt nghe thử của giáo viên.
- **Nghỉ sau khi đọc** đặt khoảng lặng cuối mỗi cảnh (mặc định 0,6 giây), để học sinh kịp nhìn hình hoặc suy nghĩ câu hỏi.
- **Hiện trong video**: tắt đi thì cảnh không có trong video và mục lục. Slide vẫn còn khi trình chiếu và trong PowerPoint.
- Muốn đổi chữ, hình hoặc thứ tự thì bấm **Sửa slide này** để sang đúng slide đó ở màn hình Slide.

### Màn hình 4: Video

Tách riêng khỏi Lời đọc vì soạn lời và xuất video là hai việc làm ở hai lúc khác nhau; gộp chung thì màn hình quá chật.

- **Bên trái**: chưa có video thì là khung xem trước theo tùy chọn đang chọn; có rồi thì phát video đã làm; video đã cũ thì có dòng nhắc. Bản xem trước và video dùng chung một khung điều khiển: thanh thời gian chia đoạn theo từng cảnh, trỏ vào thì hiện tên cảnh, mốc giờ (bản xem trước có thêm hình nhỏ của cảnh), bấm để nhảy tới.
- **Bên phải**: link cho học sinh và nút tải (khi đã có video), độ nét, hiệu ứng, phụ đề, giọng đang chọn, rồi nút **Làm video** hoặc **Cập nhật video** ghi sẵn số credit. Video đang mới nhất thì ẩn nút này.
- Còn slide thiếu lời đọc hoặc lời đọc đã cũ thì chưa làm video được; màn hình nói rõ còn mấy slide và có nút **Sang Lời đọc** mở đúng cảnh cần sửa.

#### Cập nhật video khi slide đã đổi

Video làm ra từ slide, nên slide đổi thì hệ thống tự tính xem phần nào của video bị ảnh hưởng và chỉ làm lại phần đó:

| Giáo viên thay đổi | Lời đọc | Giọng đọc | Hình video |
| :--- | :--- | :--- | :--- |
| Chữ, công thức, code hoặc thông số hình khoa học (`figure`) | Cần xem lại / viết lại slide đó | Đọc lại nếu lời đọc đổi | Dựng lại |
| Đổi hoặc gỡ hình ở bố cục `visual_focus`, `image_split` | Báo cần xem lại (bấm "Vẫn khớp" thì giữ nguyên) | Giữ nếu lời đọc không đổi | Dựng lại |
| Chỉ sửa lời đọc | Giữ bản đã sửa | Đọc lại slide đó | Dựng lại |
| Hình ở bố cục khác, màu slide | Giữ | Giữ | Dựng lại |
| Đổi thứ tự hoặc xóa slide | Giữ | Giữ | Dựng lại |
| Thêm slide | Viết mới slide đó | Đọc mới slide đó | Dựng lại |
| Đổi giọng hoặc tốc độ | Giữ | Đọc lại tất cả | Dựng lại |
| Đổi cách đọc của một từ | Giữ | Đọc lại các slide có từ đó | Dựng lại |
| Đổi khoảng nghỉ, hoặc ẩn slide khỏi video | Giữ | Giữ | Dựng lại |
| Cho slide đang ẩn hiện lại | Xem lại nếu thiếu hoặc đã cũ | Đọc nếu chưa có giọng khớp | Dựng lại |
| Chỉ sửa ghi chú đứng lớp | Giữ | Giữ | Không cần |

Khi giáo viên bấm **Cập nhật video**, hệ thống liệt kê các slide bị ảnh hưởng, việc sẽ làm và số credit. AI viết lại lời đọc cho những slide có nội dung thay đổi (miễn phí trong hạn mức ngày). Nếu lời đọc trên slide đó từng được giáo viên sửa tay (`narration_edited`) thì AI không tự ghi đè; giao diện báo rõ số slide đang chờ giáo viên chọn một trong ba cách: bấm *Cho AI viết lại*, sửa thẳng trong ô lời đọc, hoặc bấm *Vẫn khớp* (cập nhật dấu vết ngay, không phải đọc lại giọng). Duyệt xong các slide này thì xác nhận dựng.

Còn slide nào thiếu lời đọc hoặc có lời đọc cũ chưa xử lý thì chưa dựng được video, trừ slide đã ẩn khỏi video. Phải còn ít nhất một slide hiện trong video. Nhờ vậy, video không bao giờ giảng theo số liệu hay hình vẽ cũ của slide.

Hệ thống cũng không tự dựng lại mỗi khi slide đổi. Giáo viên thường sửa nhiều chỗ liền nhau, mà mỗi lần dựng đều tốn credit. File MP4 vẫn được ghép lại cả bài; cái tiết kiệm được là không phải viết và đọc lại những slide không đổi.

### Dùng lại bài cũ

Giáo viên nhân bản bài cho lớp khác hoặc năm sau mà không tốn credit. Bản mới có đủ thông tin, dàn ý và slide, nhưng không kèm video và link chia sẻ. Vì mọi hạn mức miễn phí được tính theo tài khoản mỗi ngày chứ không gắn cứng vào từng bài, việc nhân bản bài không làm lệch hạn mức sử dụng. Nếu sửa thẳng bài cũ thì slide đổi ngay, còn video giữ nguyên cho tới khi giáo viên bấm cập nhật.

---

## 4. Trạng thái và quy tắc dữ liệu

Phần này dành cho người viết code.

### 4.1. Bài giảng tách khỏi lần chạy

**Bài giảng** (`lectures`) giữ những gì thuộc về giáo viên: thông tin bài, dàn ý, slide, link chia sẻ. **Lần chạy** (`lecture_jobs`) là một lần hệ thống làm việc nền, có loại (`kind`), tiến độ, chi phí và lỗi của riêng nó.

```mermaid
stateDiagram-v2
    [*] --> draft: Tạo bài nháp (kể cả khi chưa chọn xong học liệu)
    draft --> outline_ready: Có dàn ý AI đề xuất
    outline_ready --> slides_ready: Soạn slide xong
    slides_ready --> slides_ready: Sửa tài liệu, dàn ý, slide hoặc làm video
```

Trạng thái ghi lại mốc xa nhất mà bài đã tới và không lùi. Bài đã có slide thì dù quay lại sửa màn hình Tài liệu hay sửa dàn ý vẫn mang `slides_ready`, kèm cờ `outline_outdated` hoặc `slides_outdated` khi bước trước đã đổi mà bước sau chưa cập nhật theo.

Lỗi và video đều không phải trạng thái của bài. Lần chạy lỗi thì bài đứng yên ở trạng thái cũ. Muốn biết bài có video chưa thì tìm lần chạy `video` thành công gần nhất.

| `kind` | Việc làm | Chạy khi | Kết quả ghi vào |
| :--- | :--- | :--- | :--- |
| `outline` | Đề xuất dàn ý | Có học liệu đã đọc đủ các trang trong khoảng của bài (trang trắng vẫn tính là đã đọc) và có chữ | `lectures.outline_json` |
| `slides` | Soạn slide, ghi chú, gắn hình có sẵn (với Tạo nhanh: tự lên dàn ý trước rồi soạn slide trong cùng lần chạy) | Dàn ý đã duyệt, hoặc Tạo nhanh khi học liệu `ready` | `lectures.outline_json` (nếu Tạo nhanh), `lectures.deck_json` |
| `slide_rewrite` | Soạn lại một slide | `slides_ready` | Đúng slide đó trong `lectures.deck_json` |
| `image` | Tạo hình AI cho một hoặc nhiều khung chờ | `slides_ready` | Hình của các slide đã chọn + bảng `visual_elements` |
| `narration` | Viết lời đọc cho slide còn thiếu hoặc đã cũ | `slides_ready` | `narration_script` của các slide đó |
| `video` | Đọc giọng, dựng MP4 | Mọi slide hiện trong video đều có lời đọc và không lời đọc nào cũ | `lecture_jobs.video_key` |

Nghe thử không tạo dòng trong `lecture_jobs` để không khóa bài giảng. Cách đếm lượt miễn phí trong ngày ở mục 8: dàn ý, lời đọc và tách bảng tính cả lần đang chạy, nghe thử chỉ tính khi đọc mới thành công.

### 4.2. Quy tắc

1. **Mỗi bài chỉ có một lần chạy đang hoạt động.** Yêu cầu chạy AI thứ hai trên cùng bài nhận `409`, nên bấm đúp không bị trừ tiền hai lần. Với **Tạo nhanh**, 10 credit được thu ngay khi bắt đầu lần chạy `slides` (có cờ tự lên dàn ý), không tách làm hai job rời để tránh hết tiền giữa chừng.
2. **Khóa sửa đúng phạm vi đang ghi.**
   - Đang chạy `outline` hoặc `slides`: khóa sửa toàn bộ nội dung bài giảng (`409`).
   - Đang chạy `narration`: chỉ khóa sửa trường `narration_script`.
   - Đang chạy `slide_rewrite` hoặc `image`: **chỉ khóa các slide nằm trong `target_slide_ids`**; giáo viên vẫn sửa và lưu bình thường các slide khác (máy chủ từ chối `409` chỉ khi bản lưu thay đổi nội dung của slide đang khóa, và luôn giữ media mới của slide đó).
   - Đang chạy `video`: sửa tay toàn bài bình thường, vì video dùng bản chụp `deck_snapshot` và danh sách cách đọc chụp từ lúc bấm nút. Các nút gọi AI khác trên bài đó vẫn tạm khóa theo quy tắc 1 và nói rõ lý do.
3. **Kết quả cũ chỉ bị thay khi lần chạy mới thành công, và khôi phục tách hai cấp.** Lỗi hoặc bị dừng thì dàn ý, slide và video cũ còn nguyên. Khi `slides` thành công, cả bộ slide cũ chuyển sang `lectures.deck_previous_json` trong cùng giao dịch. Khi `slide_rewrite` thành công, bản cũ của riêng slide đó chuyển sang `previous_slide` ngay trong phần tử slide đó, không ghi đè `deck_previous_json`.
4. **Hai tab không ghi đè nhau.** Mỗi lần lưu gửi kèm `content_version`. Số này đã cũ thì máy chủ trả `409` và giáo viên được mời tải bản mới mà không mất chữ đang gõ trên màn hình.
5. **Phát hiện dàn ý cũ và slide cũ.** Dàn ý lưu kèm `outline_source_hash` (tính từ thông tin tiết dạy, loại tiết, số phút từng hoạt động, sức học, tùy chọn riêng của môn, mục tiêu, học liệu và khoảng trang; không gồm chương trình dạy và `pack_version`, để sửa/xóa chương trình hay nâng phiên bản gói không làm bài đã soạn thành cũ); khi khác đi thì trả `outline_outdated = true`. Bộ slide lưu kèm `slides_source_hash` (tính từ `outline_json`); khi giáo viên lưu dàn ý mới mà chưa soạn lại slide thì trả `slides_outdated = true`.
6. **Phát hiện lời đọc cũ.** Mỗi lời đọc lưu kèm `narration_source_hash`, tính từ phần chữ nhìn thấy và thông số `figure` của slide lúc viết (cùng dấu hiệu đổi hoặc gỡ hình trên bố cục `visual_focus`, `image_split`), không gồm ghi chú đứng lớp, màu slide, thứ tự trang, khoảng nghỉ, việc ẩn khỏi video và cách đọc. Dấu vết khác đi thì slide hiện "Lời đọc cần xem lại" và chưa dựng được video cho tới khi được viết lại, sửa tay hoặc xác nhận "Vẫn khớp".
7. **Phát hiện video cũ.** `input_hash` tính từ phần nhìn thấy, hình, lời đọc sau khi thay cách đọc, giọng, khoảng nghỉ, các slide bị ẩn và tùy chọn video. Vì vậy sửa cách đọc một từ chỉ làm cũ những video có dùng từ đó. Khác đi thì hiện "Video đang là bản cũ". Chỉ sửa ghi chú đứng lớp thì video không bị coi là cũ. Hệ thống không tự dựng lại.
8. **Mỗi slide có `slide_id` cố định**, sắp xếp lại cũng không đổi. Hình, âm thanh, bản lưu `previous_slide` và mọi phép so sánh cũ/mới đều dựa vào mã này thay vì số thứ tự. Slide giáo viên tự thêm mới có `grounding_status = "manual"`.
9. **Mọi lần trừ credit đều có khóa dòng và tự hoàn khi lỗi.** Các lần chạy trên bài giảng đi qua `start_run` (`lecture_jobs`), kể cả lần chạy `outline` hay `narration` khi vượt hạn mức miễn phí ngày. Hai thao tác ngoài `lecture_jobs` khi vượt hạn mức ngày cũng đi qua cùng khóa dòng của `CreditService`: tách bảng chương trình thu ngay khi tạo, kèm `idempotency_key` để lỗi hệ thống thì hoàn đúng một lần; nghe thử chỉ thu sau khi đọc mới thành công và đã lưu được âm thanh, nên lỗi thì chưa thu gì và không có bước hoàn.
10. **Lỗi tạm thời thì tự chạy lại đúng một lần.** Mất kết nối, hết giờ chờ một lệnh gọi, hoặc dịch vụ AI, GPU, kho file trả `429`, `502`, `503`, `504` thì lần chạy về `queued`, chờ khoảng 10 giây rồi tự chạy lại, không trừ thêm credit và dùng tiếp phần đã lưu. Lượt chạy lại cũng lỗi thì mới đặt `failed` và hoàn tiền. Lỗi khác, quá giờ cả lần chạy, bị dừng, hoặc lỗi khi đã dùng quá nửa thời hạn (15 phút) thì không chạy lại. Chi tiết ở [07](07-technical-challenges-and-solutions.md), mục 6.
11. **Lần chạy dừng được.** Khi dừng, trạng thái là `cancelled` và nội dung cũ giữ nguyên; nếu đang dựng video ở `renderer` thì gửi tín hiệu hủy để giải phóng CPU ngay. Cách hoàn credit ở mục 5.
12. **Giọng lưu theo câu, và video dùng đúng bản giáo viên đã nghe.** Mỗi câu có dấu vết riêng (chữ sau khi thay cách đọc, giọng, tốc độ). Số lần đọc lại từng câu nằm ở `voice_takes` của slide, do máy chủ giữ; nó nằm trong dấu vết của cả cảnh và của video, nên đọc lại một câu làm video cũ đi và slide đó tính là phải đọc lại giọng. Đọc lại không tăng `content_version`.
13. **Cách đọc chỉ thay ngay trước khi đọc giọng.** Lời đọc lưu trong bài và phụ đề luôn giữ chữ chuẩn. Dấu vết của file giọng tính từ chữ sau khi thay, nên đổi cách đọc chỉ làm đọc lại đúng các slide có từ đó.

---

## 5. Chi phí

| Hành động | Credit | Ghi chú |
| :--- | :---: | :--- |
| Nạp chương trình dạy (AI tách bảng) | 0 | Miễn phí trong hạn mức ngày của tài khoản; vượt hạn mức ngày: **1 credit/lần** |
| Tải học liệu (gồm cả gộp nhiều ảnh chụp) | 0 | |
| Đề xuất dàn ý (`outline`) | 0 | Miễn phí trong hạn mức ngày của tài khoản; vượt hạn mức ngày: **1 credit/lần** |
| Sửa dàn ý | 0 | Không giới hạn |
| Soạn slide (`slides` hoặc Tạo nhanh) | 10 | Thu khi duyệt dàn ý hoặc xác nhận Tạo nhanh, chưa gồm hình AI |
| Hình từ tài liệu, TikZ vẽ từ thông số, từ kho hoặc giáo viên tự thêm / gỡ hình | 0 | Gồm cả mỗi lần sửa thông số hình khoa học |
| Hình AI (`image`) | 2 mỗi hình | Chỉ trừ khi giáo viên bấm tạo; hình nào lỗi hoàn hình đó; hình tạo ra lưu vào kho chung của môn |
| AI soạn lại một slide (`slide_rewrite`) | 1 | Lưu bản cũ vào `previous_slide` của riêng slide đó |
| Lưu, khôi phục, trình chiếu, tải PowerPoint, nhân bản | 0 | |
| Viết lời đọc (`narration`), nghe thử (`preview`) | 0 | Miễn phí trong hạn mức ngày của tài khoản; vượt hạn mức ngày: **1 credit/lần**. Mỗi lần bấm nghe mà phải đọc mới là một lượt, dù một câu hay cả cảnh |
| Lưu cách đọc, xem trước video trên trang | 0 | Nghe thử cách đọc tính như nghe thử |
| Dựng video lần đầu | 15 | |
| Cập nhật video | 2 + 1 mỗi slide phải đọc lại giọng, tối đa 15 | So với video thành công gần nhất. Đổi cách đọc tính theo số slide có từ đó; đọc lại một câu tính như đọc lại slide đó; chỉ đổi khoảng nghỉ hoặc ẩn slide thì 2 credit |

Lấy một tiết 45 phút với 13 slide làm ví dụ. Bỏ ra 10 credit là có bài để dạy. Tạo thêm 3 hình AI thì thành 16. Làm cả video thì thành 31. Sau này sửa chữ ở 2 slide rồi cập nhật video sẽ tốn 2 + 2 = 4 credit.

Giáo viên thấy số tiền chính xác trên nút trước khi bị trừ; miễn phí thì nút không ghi gì (kể cả khi chạm ngưỡng chuyển sang 1 credit cho lượt vượt hạn mức ngày). Lần chạy lỗi do hệ thống thì được hoàn đúng số tiền đã thu, tối đa một lần; lỗi tạm thời thì tự chạy lại một lần trước, vẫn lỗi mới hoàn (mục 4.2, quy tắc 10). Nếu giáo viên tự bấm **Dừng**: lần chạy còn nằm trong hàng đợi hoặc đang chờ tự chạy lại (`queued`, kể cả khi lượt đầu đã làm được một phần), hoặc lần chạy `video` chưa phát sinh đọc giọng mới và vẫn đang xếp hàng chờ tới lượt ở dịch vụ `renderer`, sẽ được hoàn đủ; đã bắt đầu xử lý thì không hoàn. Số tiền hoàn chỉ chốt khi máy chủ xử lý lệnh dừng, nên hộp xác nhận nút **Dừng** chỉ ghi điều kiện hoàn; dừng xong màn hình báo số credit thực nhận lại. Xóa chương trình đang tách cũng theo cách này: còn trong hàng đợi thì được hoàn credit và trả lại lượt miễn phí, worker đã bắt đầu tách thì không.

---

## 6. Chờ đợi và khi có sự cố

Mọi việc dài của AI (kể cả quét OCR nền cho PDF scan nhiều trang) đều chạy nền, và bài nháp đã được lưu trong cơ sở dữ liệu nên giáo viên cứ đóng trang; mở lại sẽ thấy đúng thông tin tiết dạy và tiến độ hiện tại. Màn hình chờ hiện thời gian dự kiến dựa trên các lần chạy cùng loại gần đây; khi chưa đủ dữ liệu thì không hiện con số nào thay vì đoán. Lần chạy nào cũng có nút **Dừng**: hộp xác nhận ghi điều kiện hoàn, dừng xong báo số credit đã hoàn (mục 5).

Bản đầu chỉ báo kết quả trong danh sách bài giảng, chưa gửi email.

| Tình huống | Giáo viên thấy | Dữ liệu và credit |
| :--- | :--- | :--- |
| File hỏng hoặc không có chữ | Lý do cụ thể, mời chọn file khác | Bài nháp (nếu đã nhập thông tin) còn nguyên, 0 credit |
| PDF scan dài đang quét OCR nền | Tiến độ đọc trang; đóng trang mở lại vẫn tiếp tục | Bài nháp đã lưu, tự nối sang đề xuất dàn ý khi xong, 0 credit |
| Tài liệu dài hơn giới hạn đọc | Mời chọn khoảng trang, tối đa 30 | Chưa đọc chữ cho tới khi chọn |
| Không tách được bảng chương trình | Lý do, mời dán chữ hoặc nhập tay | File đã tải còn nguyên, hoàn 1 credit nếu là lượt trả phí |
| Tài liệu thiếu phần môn học cần | Thiếu gì, ảnh hưởng hoạt động nào | Vẫn đi tiếp được |
| Hết lượt miễn phí trong ngày (dàn ý, lời đọc, nghe thử, tách chương trình) | Báo đã hết lượt miễn phí hôm nay, hỏi xác nhận dùng tiếp với 1 credit | Không bị khóa cứng; đồng ý mới trừ 1 credit |
| Thiếu credit | Số cần và số đang có | Bài giữ nguyên bước hiện tại |
| AI, GPU hoặc kho file lỗi tạm thời | "Dịch vụ AI đang bận, sẽ tự thử lại sau ít giây"; chữ dàn ý đang hiện được xóa để viết lại | Tự chạy lại một lần, không trừ thêm credit; vẫn lỗi thì theo các dòng dưới |
| Soạn slide (hoặc Tạo nhanh) lỗi | Nút "Thử lại" | Dàn ý/slide cũ còn, hoàn đủ tiền lần chạy |
| Thông số hình khoa học không vẽ được | Lúc soạn: khung xám kèm gợi ý. Lúc sửa: báo ô nào sai | Không làm hỏng lần soạn slide; hình cũ còn nguyên, 0 credit |
| Tạo hình lỗi | Khung xám còn nguyên, nút "Thử lại" | Hoàn đúng số hình lỗi; các slide khác không bị khóa |
| Dựng video lỗi | Nút "Thử lại" | Slide, lời đọc và video cũ còn, hoàn tiền lần chạy |
| Máy chủ dừng đột ngột | Báo lỗi trong khoảng nửa giờ | Tự thu hồi lần chạy và hoàn tiền (`PR-CORE-05`) |
| Link chia sẻ đã tắt | Học sinh thấy "Link không còn hoạt động" và lời nhắc hỏi lại thầy cô | Video của giáo viên không bị xóa |

---

## 7. Phạm vi bản đầu

Bản đầu có đủ bốn màn hình ở mục 3: nạp chương trình dạy (gồm cả `.xlsx`), tải tài liệu hoặc gộp nhiều ảnh chụp trang sách, chọn khoảng trang, 7 gói môn học mặc định bao phủ chương trình phổ thông, sửa và duyệt dàn ý, sửa slide với hình gốc, hình khoa học vẽ từ thông số, khung chờ hình và gỡ hình, đối chiếu nguồn, khôi phục hai cấp (cả bộ hoặc một slide), cảnh báo khi dàn ý/slide/lời đọc/video đã cũ, trình chiếu kèm ghi chú, tải PowerPoint (công thức và hình khoa học xuất PNG sắc nét), sửa video theo cảnh (lời đọc, cách đọc, khoảng nghỉ, ẩn slide, xem trước), làm video kèm mục lục phần và tốc độ phát trên trang học sinh, chia sẻ link và nhân bản bài.

Những thứ sau để lại cho sau, vì thiếu chúng giáo viên vẫn đi hết được luồng chính:

- Tạo gói môn học hoàn toàn mới bằng AI. Phần đã có trong code vẫn giữ, nhưng đặt ở chỗ phụ. Việc chọn từ 7 gói mặc định và sửa tiêu chuẩn thành bản riêng thì thuộc bản đầu.
- Kho Visual Element và `SlideElement` theo môn ([spec/04](04-subject-design-and-element-library.md)).
- Gõ sửa chữ thẳng trên slide.
- Dựng phim nhiều lớp: cắt ghép MP4, kéo mốc phụ đề, nhạc nền, chèn video ngoài, tùy chỉnh hiệu ứng chi tiết. Ai cần thì tải MP4 về sửa bằng phần mềm khác.
- Cùng một từ nhưng đọc khác nhau tùy bài hoặc tùy câu.
- Nâng cấp file PowerPoint cũ mà giữ nguyên bố cục. Hiện chỉ lấy chữ, ghi chú và hình làm học liệu.
- Đưa bản sửa trong PowerPoint trở lại web, hoặc xuất công thức Toán thành đối tượng công thức sửa trực tiếp trong PowerPoint (bản đầu xuất ảnh PNG sắc nét kèm mã gốc ở Notes).
- Ghép nhiều tài liệu khác loại (ví dụ vừa PDF vừa Word) vào cùng một bài. Bản đầu mỗi bài gắn một học liệu (riêng nhiều ảnh chụp trang sách được gộp thành một học liệu nhiều trang ngay lúc tải lên).
- Lịch sử nhiều hơn một phiên bản trước cho cùng một slide hoặc cả bộ.
- Giao bài, chấm điểm và thống kê học sinh xem.
- Giọng đọc của chính giáo viên.

---

## 8. Điểm còn mở

Mấy con số dưới đây là mức cấu hình ban đầu để triển khai. Tất cả đặt thành biến môi trường trong `core/config.py`, không viết cứng.

| Câu hỏi | Cấu hình ban đầu |
| :--- | :--- |
| Có miễn phí vài lần cập nhật video đầu không? | Không, vì phí theo phần thay đổi đã thấp (`2 + 1/slide`, trần `15`) |
| Hạn mức miễn phí mỗi ngày cho một tài khoản (lần đang chạy cũng tính; lần lỗi hoặc bị **Dừng** được trả lại lượt. Xóa bài giảng không lấy lại được lượt đã dùng. Nghe thử chỉ tính khi đọc mới thành công. Tách bảng: xóa chương trình khi worker đã bắt đầu thì vẫn mất lượt) | Tách bảng chương trình: **5** · Đề xuất dàn ý: **15** · Viết lời đọc: **10** · Nghe thử mới: **30** |
| Khi vượt hạn mức miễn phí trong ngày | Vẫn cho chạy tiếp với **1 credit/lần** (có hỏi xác nhận trước; nghe lại đoạn đã có không tính lượt) |
| Phí nhờ AI soạn lại một slide | **1 credit** |
| Trần số slide của một bài | Số slide theo nội dung; trần an toàn `MAX_DECK_SLIDES` = **60**. Phí soạn vẫn 10 credit, xem lại sau khi đo chi phí thật ở `PR-AI-06` |
| Hạn của link chia sẻ | Link chia sẻ không hết hạn cho tới khi giáo viên tắt; URL file video ký bên dưới có hạn vài giờ và trang xem tự xin lại khi sắp hết hạn |

Ngoài ra còn vài điều ta đang đoán về giáo viên. Trước khi làm các thẻ web từ `PR-FE-10`, nên mang bản vẽ màn hình đi hỏi 3–5 người, vì câu trả lời có thể giúp tinh chỉnh thêm bốn màn hình:

- Họ bắt đầu soạn từ tài liệu hay từ bài cũ?
- Họ có thật sự đọc dàn ý trước khi duyệt không?
- Vào lớp, họ mang file PowerPoint hay mở web?
- Họ gửi video cho học sinh qua kênh nào?
- Họ có tìm ra và tự chỉnh cách đọc không, hay cần hệ thống tô sẵn từ dễ đọc sai?
- Chương trình dạy của họ đang ở dạng file nào (Excel, Word hay PDF), và họ có sẵn lòng nạp vào không?
