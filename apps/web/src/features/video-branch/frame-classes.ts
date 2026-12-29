/** Kích thước khung slide 16:9, dùng chung cho màn hình Lời đọc và Video. */

// Từ cỡ lg, khung lấy trọn phần chiều cao còn trống mà không vượt chiều rộng cột.
export const FRAME_AREA =
  "flex items-center justify-center lg:min-h-28 lg:flex-1 lg:[container-type:size]";
// Màn hình hẹp: chừa khoảng 42rem cho các phần khác, nhưng không nhỏ hơn 18rem.
export const FRAME_SIZE =
  "w-[max(18rem,min(100%,calc((100dvh-42rem)*16/9)))] lg:w-[min(100cqw,calc(100cqh*16/9))]";
