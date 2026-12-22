# Quyết định 006: Hình khoa học do TikZ vẽ từ thông số

## Vấn đề gặp phải
Hình khoa học cần đúng góc, đúng số và có nhãn. Hình AI của dự án cố ý không có chữ, lại dễ sai chi tiết, nên không thay được đồ thị, sơ đồ lực hay mạch điện. Trong khi đó tài liệu của giáo viên không phải lúc nào cũng có hình dùng được.

## Lựa chọn của dự án
1. **Một công cụ vẽ duy nhất là TikZ** cùng các gói quen thuộc của nó, chạy bằng Tectonic. Ưu tiên gói lâu năm, được dùng rộng rãi trong giới học thuật.
2. **AI hiểu bài, code tính toán.** AI chọn loại hình và lấy thông số. SymPy và công thức viết sẵn lo cực trị, dấu, hướng lực, vị trí ảnh.
3. **Hình khó thì không vẽ.** Giáo viên tải hình lên hoặc bấm tạo bằng AI.
4. Thứ tự tìm hình: tài liệu, hình vẽ từ thông số, kho hình, rồi khung chờ. Hình AI vẫn chỉ được tạo khi giáo viên bấm.
5. Vẽ ở máy chủ thành một file PNG để web, video và PowerPoint giống nhau. Vẽ và sửa đều miễn phí.

## Vì sao không để AI tính
AI tính sai thì hình vẫn trông đúng, nên giáo viên khó phát hiện. Giáo viên sửa một hệ số thì phải gọi lại AI. Bảng biến thiên và đồ thị do AI điền riêng còn có thể lệch nhau.

## Cách đã cân nhắc nhưng không chọn
- **Typst**: đã vẽ thử tốt, và có gói Toán, Lý tự tính sẵn. Nhưng các gói theo môn còn rất mới, ít người dùng, và gói phân tử không phát hiện sai hóa trị.
- **Matplotlib + Schemdraw + RDKit**: từng loại đều tốt, nhưng là ba công cụ với ba kiểu nét vẽ, và hình học cùng sơ đồ lực phải tự dựng.
- **Để AI viết code TikZ rồi chạy**: vẽ được nhiều loại hơn, nhưng LaTeX đọc được file trên máy chủ và giáo viên không sửa được hình.
- **JSXGraph, Mafs (vẽ trên trình duyệt)**: hợp với hình tương tác, nhưng PowerPoint vẫn cần ảnh nên phải có thêm một đường vẽ thứ hai.

## Đánh đổi
- Dự án phải tự viết phần nối giữa tính toán và mẫu vẽ, nhiều hơn so với dùng Typst.
- Hình không gian phải làm mẫu riêng cho từng khối vì không có gói tự tính nét khuất.
- Phân tử chỉ vẽ được chất có trong danh sách đã kiểm tra.
- LaTeX đọc được file, nên nhãn phải được thoát ký tự và tiến trình vẽ phải bị cô lập.
- Thông số do AI lấy vẫn có thể sai, nên phải đối chiếu với tài liệu và cho giáo viên sửa.
- Ảnh Docker của `apps/api` nặng thêm khoảng 74 MB cho Tectonic và bộ gói đã thử, chưa kể SymPy.

Chi tiết: [04, mục 6](../04-subject-design-and-element-library.md).
