# Plan: ngu-van-giao-dien
## Goal
Hai khối slide của gói Ngữ văn vẽ được trên web và video, sửa được ở trang Slide: đoạn trích có chú giải và bảng kiểm. Hộp thoại thêm khối chỉ hiện khối của môn đang dạy. Người khác đang làm phần Python, đừng đụng file .py và manifest.json.
## Dữ liệu hai khối (chung cho cả hai phần, mẫu ở lecture_packs/literature/samples.json)
- literature.annotated_excerpt: title? (tối đa 160 chữ), author? (160), lines: 1 đến 16 dòng, mỗi dòng tối đa 600 chữ, dòng trống để ngắt khổ nhưng phải có ít nhất một dòng có chữ; notes: 0 đến 6 mục {target: cụm từ trong đoạn trích, tối đa 160 chữ; text: chú giải, tối đa 300 chữ}, cả hai không được trống.
- literature.checklist: title? (160), items: 1 đến 8 tiêu chí, mỗi mục 1 đến 200 chữ.

## Steps
1. Đọc packages/design-system/src/ports/blocks.ts, components/elements/ (cách 19 khối cũ vẽ, chọn cỡ chữ và màu), apps/web/src/features/slide-studio/ElementPanel.tsx, ElementPicker.tsx, SlideStudio.tsx, và hai file test khóa.
2. literature/excerpt.ts và checklist.ts: kiểu dữ liệu và hàm thuần theo blocks.test.mjs. Chỉ import type từ @lecture/design-system để node --test chạy được. Khung sửa phải mở được khi đang gõ dở, chỗ sai báo qua problems.
3. AnnotatedExcerpt.tsx và Checklist.tsx: phần Canvas. Đoạn trích bên trái giữ đúng ngắt dòng và khoảng cách khổ; cụm từ được chú giải tô nền và có số nhỏ, cột chú giải bên phải đánh cùng số. Không có chú giải thì đoạn trích dùng hết chiều ngang. Bảng kiểm có ô vuông trước từng tiêu chí. Màu, chữ lấy từ ctx và bảng màu của slide, đủ tương phản trên cả 4 bảng màu. Vẽ xác định, không dùng trạng thái hay hiệu ứng vì Remotion cũng dùng. Chiều cao ước tính ở height phải sát phần vẽ để chữ không tràn slide.
4. Khung sửa ở cột phải, ít nút: ô Tên đoạn trích, Tác giả, một ô văn bản lớn cho đoạn trích (mỗi dòng một câu thơ), danh sách chú giải (cụm từ, chú giải, nút xóa), nút Thêm chú giải lấy luôn chữ đang bôi đen trong ô văn bản. Bảng kiểm: tên, danh sách tiêu chí, thêm, xóa. Hiện lỗi cạnh đúng ô. Có nhãn cho trình đọc màn hình. Dùng cùng kiểu nút và ô như các khối cũ; gói không import được từ apps/web nên dùng lớp CSS đang có. Kiểm tra Tailwind có quét thư mục packages/subject-packs chưa, chưa thì thêm.
5. Đăng ký hai khối trong lecture_packs/index.ts, nhãn "Đoạn trích có chú giải" và "Bảng kiểm".
6. slide-studio/pack-blocks.ts theo pack-blocks.test.mjs, truyền mã môn của bài vào ElementPicker, chỉ hiện khối của môn hoặc khối môn đó có ưu tiên. Khối đã hiện ở nhóm "Hay dùng cho môn này" thì không lặp ở nhóm "Của môn học"; nhóm trống thì ẩn.
## Files
- packages/subject-packs/lecture_packs/index.ts
- packages/subject-packs/lecture_packs/literature/
- packages/subject-packs/package.json
- pnpm-lock.yaml
- apps/web/src/
- packages/design-system/src/
## Locked
- packages/subject-packs/lecture_packs/literature/samples.json
- packages/subject-packs/lecture_packs/literature/blocks.test.mjs
- apps/web/src/features/slide-studio/pack-blocks.test.mjs
- packages/design-system/src/tokens/
## Check
cd apps/web && npx tsc --noEmit
