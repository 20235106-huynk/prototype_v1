/** Khối mẫu nhóm CNTT & Lập trình (PR-DS-05), mỗi loại một bản ngắn và một bản dài. */
export const CS_ELEMENTS: Record<string, { short: object; long: object }> = {
  code_spotlight: {
    short: {
      type: "code_spotlight",
      language: "python",
      filename: "tong.py",
      code: "def tong(a, b):\n    return a + b\n\nprint(tong(2, 3))",
      highlight_lines: [2],
      caption: "Hàm trả về tổng, không in ra màn hình",
    },
    long: {
      type: "code_spotlight",
      language: "python",
      filename: "tim_kiem_nhi_phan.py",
      code: [
        "def tim_kiem_nhi_phan(day_so, can_tim):",
        '    """Trả về vị trí của can_tim trong dãy đã sắp xếp tăng dần, hoặc -1 nếu không có phần tử đó."""',
        "    trai, phai = 0, len(day_so) - 1",
        "    while trai <= phai:",
        "        giua = (trai + phai) // 2",
        "        if day_so[giua] == can_tim:",
        "            return giua",
        "        if day_so[giua] < can_tim:",
        "            trai = giua + 1",
        "        else:",
        "            phai = giua - 1",
        "    return -1",
        "",
        "print(tim_kiem_nhi_phan([1, 3, 5, 7, 9], 7))",
      ].join("\n"),
      highlight_lines: [5, 6, 7],
      caption: "Mỗi vòng lặp bỏ đi một nửa dãy, nên dãy một triệu phần tử chỉ cần khoảng 20 vòng",
    },
  },
  io_trace: {
    short: { type: "io_trace", input: "5 3", output: "8" },
    long: {
      type: "io_trace",
      title: "Chạy thử với dãy có phần tử trùng nhau",
      input_label: "Dữ liệu nhập từ bàn phím",
      input: "7\n4 2 9 2 7 4 1\nsap_xep --tang-dan --bo-trung-lap --hien-tung-buoc",
      output_label: "Kết quả in ra màn hình",
      output: "Bước 1: [2, 4, 9, 2, 7, 4, 1]\nBước 2: [2, 2, 4, 9, 7, 4, 1]\nBước 3: [1, 2, 2, 4, 4, 7, 9]\nSau khi bỏ trùng: [1, 2, 4, 7, 9]",
      note: "Số lần so sánh phụ thuộc thứ tự ban đầu của dãy, còn kết quả cuối cùng thì không",
    },
  },
  flow_diagram: {
    short: {
      type: "flow_diagram",
      nodes: [
        { id: "a", label: "Trình duyệt" },
        { id: "b", label: "Máy chủ" },
        { id: "c", label: "Cơ sở dữ liệu" },
      ],
      edges: [
        { from: "a", to: "b", label: "HTTP" },
        { from: "b", to: "c", label: "SQL" },
      ],
    },
    long: {
      type: "flow_diagram",
      title: "Đường đi của một yêu cầu dựng video bài giảng",
      nodes: [
        { id: "web", label: "Trình duyệt của giáo viên", sublabel: "Bấm nút Dựng video" },
        { id: "api", label: "Máy chủ ứng dụng", sublabel: "Kiểm tra quyền và số credit còn lại" },
        { id: "queue", label: "Hàng đợi công việc", sublabel: "Giữ thứ tự, không mất việc khi khởi động lại" },
        { id: "worker", label: "Tiến trình xử lý nền", sublabel: "Đọc lời giảng và ghép hình" },
        { id: "store", label: "Kho lưu trữ tệp tin", sublabel: "Giữ video đã dựng xong" },
      ],
      edges: [
        { from: "web", to: "api", label: "gửi yêu cầu" },
        { from: "api", to: "queue", label: "thêm việc" },
        { from: "queue", to: "worker", label: "lấy việc" },
        { from: "worker", to: "store", label: "lưu video" },
        { from: "store", to: "web", label: "trả đường dẫn xem video" },
      ],
    },
  },
  complexity_chips: {
    short: {
      type: "complexity_chips",
      time_complexity: "O(log n)",
      space_complexity: "O(1)",
      pros: ["Rất nhanh với dãy lớn"],
      tradeoffs: ["Dãy phải được sắp xếp trước"],
    },
    long: {
      type: "complexity_chips",
      time_complexity: "O(n log n) trung bình, O(n²) khi chọn chốt xấu",
      space_complexity: "O(log n) cho ngăn xếp đệ quy",
      pros: [
        "Sắp xếp ngay trong mảng ban đầu nên hầu như không tốn thêm bộ nhớ",
        "Thường nhanh hơn sắp xếp trộn trên dữ liệu thật vì truy cập bộ nhớ liền mạch",
        "Dễ chia việc cho nhiều nhân xử lý",
      ],
      tradeoffs: [
        "Không giữ thứ tự ban đầu của các phần tử bằng nhau",
        "Chọn chốt không khéo thì chậm hẳn với dãy đã gần sắp xếp",
        "Đệ quy sâu có thể tràn ngăn xếp nếu không giới hạn",
      ],
    },
  },
};
