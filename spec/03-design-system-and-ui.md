# 03. Hệ Thống Giao Diện (Sáng/Tối) & Khung Thiết Kế Slide Dùng Chung

Trong dự án này có hai phần giao diện riêng biệt nhưng dễ bị nhầm với nhau:
1. **Giao diện của ứng dụng web** (`apps/web`): các nút bấm, thẻ Card, ô nhập liệu và chế độ nền **Sáng / Tối** của trang web.
2. **Giao diện của tờ Slide 16:9** (`packages/design-system` → `apps/web` + `apps/renderer` + `apps/api`): màu sắc, cỡ chữ và bố cục của chính bài giảng được xuất ra.

Gói [`packages/design-system`](../packages/design-system) đứng ở giữa để giữ cho hai phần này sạch sẽ, không phải copy-paste kiểu dữ liệu hay CSS qua lại giữa các app.

```mermaid
flowchart LR
    subgraph Pkg["packages/design-system"]
        CSS["tokens/ui-tokens.css\n(Biến màu nền Sáng/Tối cho Web)"]
        Themes["tokens/themes.json\n(4 bảng màu của tờ Slide)"]
        Types["types/*\n(Kiểu dữ liệu Slide & API)"]
        Canvas["components/SlideCanvas.tsx\n(Khung vẽ Slide 16:9 bằng React)"]
    end

    CSS --> Web["apps/web\n(Giao diện người dùng)"]
    Themes --> Canvas
    Types --> Canvas
    Canvas -->|Xem trước ngay khi gõ sửa| Web
    Canvas -->|Vẽ từng khung hình video MP4| Remotion["apps/renderer\n(Dịch vụ Remotion)"]
    Themes -->|Đọc chung bảng màu| API["apps/api/app/media\n(Kiểm tra dữ liệu & xuất HTML5/PNG)"]
```

---

## 1. Giao diện ứng dụng Web & Chế độ Sáng / Tối

### 1.1. Dùng biến màu ngữ nghĩa thay vì gắn cứng mã màu
Toàn bộ bảng màu của ứng dụng web nằm tại [ui-tokens.css](../packages/design-system/src/tokens/ui-tokens.css), khai báo hai bộ giá trị cho `[data-theme="light"]` và `[data-theme="dark"]` rồi nối thẳng vào `@theme inline` của Tailwind CSS v4.

Khi viết giao diện trong `apps/web/src/`, lập trình viên dùng các class theo vai trò thay vì gõ `bg-slate-900` hay `text-white`:
- **Nền**: `bg-canvas` (nền trang), `bg-canvas-subtle` (ô lồng bên trong), `bg-surface` (thẻ Card), `bg-surface-elevated` (nút phụ).
- **Chữ & Viền**: `text-fg` (chữ chính), `text-fg-secondary`, `text-fg-muted`, `border-border`, `border-border-strong`.
- **Màu nhấn & Trạng thái**: `bg-brand`, `text-brand-text`, `bg-accent-subtle`, `text-success`, `text-warning`, `text-danger`.

Nhờ vậy chỉ cần đổi thuộc tính `data-theme` trên thẻ `<html>` là toàn bộ trang chuyển mượt giữa nền Sáng và nền Tối. Trong [layout.tsx](../apps/web/src/app/layout.tsx) có sẵn một đoạn script ngắn đọc `localStorage('lecture-ui-theme')` ngay trước khi trang vẽ khung đầu tiên để không bị nháy trắng khi tải lại trang.

### 1.2. Cách chia thư mục trong `apps/web/src/`
```text
apps/web/src/
├── app/                        # Cấu hình trang của Next.js (layout.tsx, page.tsx, globals.css)
├── ui/                         # Các thành phần cơ bản không chứa logic bài giảng:
│                               # Button, Card, Badge, Tabs, Progress, Alert, FormControls, ThemeToggle
├── features/                   # 6 khu vực nghiệp vụ trên màn hình:
│   ├── top-bar/TopBar.tsx      # Thanh tiêu đề, số dư credit, nút đổi Sáng/Tối
│   ├── auth/LoginView.tsx      # Màn hình đăng nhập
│   ├── create-lecture/         # Form chọn file, chọn môn học & ngăn tùy chỉnh thêm
│   ├── subject-packs/          # Hộp thoại tạo gói môn học mới cùng AI (PackBuilderModal.tsx)
│   ├── job-progress/           # Thanh tiến độ, nhật ký các bước soạn & bản nháp dàn ý
│   └── slide-studio/           # Màn hình sửa từng slide (kèm khung xem trước 16:9), xem Video & HTML5
└── lib/                        # Hàm gọi REST API (api.ts) & Context lưu chế độ Sáng/Tối (theme.tsx)
```

---

## 2. Thiết kế của tờ Slide bài giảng

### 2.1. Bốn bảng màu có sẵn (`themes.json`)
File [themes.json](../packages/design-system/src/tokens/themes.json) định nghĩa 4 bảng màu có độ tương phản chữ/nền rõ ràng, dễ đọc cả trên máy tính cá nhân lẫn máy chiếu lớp học:

| Mã bảng màu | Tông nền | Hợp với trường hợp nào? |
| :--- | :---: | :--- |
| `academic_dark` | Tối (`#0F172A`) | Mặc định khi xem video, môn Tổng quát và CNTT |
| `stem_blueprint` | Tối xanh đậm (`#0B132B`) | Môn Toán – Lý – Hóa – Kỹ thuật (làm nổi công thức toán) |
| `modern_light` | Sáng (`#F8FAFC`) | Chiếu trong phòng học nhiều ánh sáng, môn Sinh – Địa – KHTN và Kinh tế – Xã hội – Pháp luật – Quản trị |
| `minimal_slate` | Xám sáng (`#F1F5F9`) | Môn Ngữ văn – Lịch sử, Ngoại ngữ hoặc bài nhiều tư liệu đọc |

### 2.2. Tám kiểu bố cục Slide (`layout`)
Mỗi đối tượng `SlideSpec` chọn 1 trong 8 kiểu bố cục được vẽ bởi [SlideCanvas.tsx](../packages/design-system/src/components/SlideCanvas.tsx):
1. `title`: Trang bìa mở đầu bài hoặc mở đầu chương (tiêu đề lớn căn giữa, dòng mô tả phụ và hộp ghi chú).
2. `bullets`: Danh sách các ý chính (tối đa 8 ý).
3. `two_column`: Hai cột đặt cạnh nhau để so sánh lý thuyết – thực tế hoặc đúng – sai (`left_column`, `right_column`).
4. `image_split`: Chữ bên trái, hình minh họa bên phải (hình từ tài liệu, từ kho, của giáo viên hoặc AI).
5. `visual_focus`: Ưu tiên hình ảnh/sơ đồ lớn ở giữa kèm tối đa 3 ô giải thích ngắn bên dưới.
6. `formula_walkthrough`: Khung công thức toán **KaTeX** (`formula_latex`) đặt nổi bật phía trên phần giải nghĩa ký hiệu.
7. `code_walkthrough`: Hộp hiển thị mã nguồn (`code_block` + nhãn ngôn ngữ `code_language`) kèm lời phân tích.
8. `summary`: Trang chốt bài với các thẻ tóm tắt đánh dấu tích `✓`.

### 2.3. Vì sao khung xem trước trên Web khớp 100% với Video MP4?
Component `<SlideCanvas />` luôn vẽ trên kích thước chuẩn `1920×1080` (tự nhân tỉ lệ khi xuất `1280×720`):
- Ở màn hình **Sửa từng Slide** trên trình duyệt ([SlideStudio.tsx](../apps/web/src/features/slide-studio/SlideStudio.tsx)), `<ResponsiveSlideViewport />` dùng `ResizeObserver` thu phóng khung `1920×1080` đó vừa khít cột bên trái. Giáo viên gõ sửa chữ tới đâu, slide cập nhật ngay tới đó mà không cần gọi lên máy chủ.
- Khi giáo viên bấm **Dựng video**, dịch vụ Remotion ([LectureComposition.tsx](../packages/design-system/src/video/LectureComposition.tsx)) nạp lại đúng component `<SlideCanvas />` đó, gắn thêm hiệu ứng chuyển động, lớp phụ đề và file âm thanh để ghi ra file MP4.
- **Khung chờ hình** là ngoại lệ có chủ đích: chỗ chưa có hình hiện khung xám ở màn hình soạn, còn trình chiếu và video ẩn khung và dàn lại chữ (`PR-PIPE-08`). Riêng bố cục `visual_focus` khi chưa có hình sẽ tự dàn các ô chú thích thành thẻ nội dung cân đối thay vì để khoảng trống lớn ở giữa. `<SlideCanvas />` nhận chế độ hiển thị để làm việc này.
- Riêng trên mỗi slide có tách rõ 2 ô văn bản: **Ghi chú cho người dạy** (`speaker_notes` — gợi ý ngắn để đứng lớp, hiện ở màn hình trình chiếu của giáo viên và phần Notes của PowerPoint, không hiện cho học sinh) và **Lời thuyết minh TTS** (`narration_script` — lời giảng đầy đủ, không lẫn ký hiệu LaTeX, để máy đọc trong video). Theo [11-user-flow.md](11-user-flow.md), ghi chú được soạn cùng slide, còn lời đọc chỉ được viết khi giáo viên chọn làm video (`PR-FLOW-06`).

---

## 3. Mở rộng Design System theo từng môn học & Kho Visual Element tái sử dụng

Để mỗi môn học có bản sắc sư phạm riêng mà không phá vỡ khung `<SlideCanvas />` `1920×1080` dùng chung ở trên, hệ thống mở rộng theo **kiến trúc 3 tầng** (xem đặc tả đầy đủ tại [04-subject-design-and-element-library.md](04-subject-design-and-element-library.md)):

1. **Core Foundation (Cố định)**: Khung `1920×1080`, vùng an toàn phụ đề video, thang chữ và quy tắc chống tràn dòng.
2. **Subject Visual & Motion Preset (Theo môn)**: Họa tiết nền mờ đặc trưng (`blueprint_grid` cho STEM, `terminal_dots` cho CNTT, `editorial_lines` cho Kinh tế – Xã hội), nhịp hiệu ứng trên Remotion và hậu tố khóa nét vẽ AI (`visual_style_prompt`), trong khi vẫn cho phép giáo viên đổi nền Sáng/Tối tùy ánh sáng lớp học.
3. **Domain Elements & Kho Visual Element AI tái sử dụng**:
   - **Khối cấu trúc có chữ (`SlideElement` bằng React/SVG/KaTeX)**: `theorem_box`, `formula_legend`, `step_derivation`, `code_spotlight`, `io_trace`, `flow_diagram`, `stat_cards`, `timeline_strip`, `vocab_card`, `grammar_pattern`, `dialogue_bubbles`...
   - **Hình họa không chữ (`visual_elements` bằng `FLUX.2` + tách nền PNG trong suốt)**: Hệ thống tìm trong kho `pgvector` khi soạn slide; không có thì để khung chờ. Hình mới chỉ được tạo khi giáo viên bấm, rồi lưu vào R2/MinIO để các bài sau dùng lại.
