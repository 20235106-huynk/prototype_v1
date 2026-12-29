/** Khối mẫu nhóm Kinh tế – Xã hội – Luật – Sử (PR-DS-06), mỗi loại một bản ngắn và một bản dài. */
export const HUMANITIES_ELEMENTS: Record<string, { short: object; long: object }> = {
  stat_cards: {
    short: {
      type: "stat_cards",
      items: [
        { value: "1986", label: "Bắt đầu Đổi mới" },
        { value: "+18,5%", label: "Xuất khẩu tăng" },
      ],
    },
    long: {
      type: "stat_cards",
      items: [
        {
          value: "Điều 14",
          label: "Quyền con người, quyền công dân được công nhận, tôn trọng, bảo vệ",
          detail: "Chỉ có thể bị hạn chế theo quy định của luật trong trường hợp cần thiết",
          source: "sec_02",
        },
        {
          value: "100,3 triệu người",
          label: "Dân số Việt Nam năm 2023",
          detail: "Hơn một phần ba sống ở thành thị, tỉ lệ này tăng đều qua các năm",
          source: "sec_03",
        },
        {
          value: "$1.250,75",
          label: "Giá trị một đơn hàng mẫu trước thuế và phí vận chuyển",
          detail: "Dùng để so sánh hai cách tính giá thành sản phẩm trong bài tập nhóm",
          source: "Báo cáo tài chính quý III",
        },
      ],
    },
  },
  timeline_strip: {
    short: {
      type: "timeline_strip",
      milestones: [
        { period: "1945", title: "Tuyên ngôn Độc lập" },
        { period: "1954", title: "Chiến thắng Điện Biên Phủ" },
        { period: "1975", title: "Thống nhất đất nước" },
      ],
    },
    long: {
      type: "timeline_strip",
      title: "Các giai đoạn phát triển của phong trào công nhân Việt Nam đầu thế kỉ XX",
      milestones: [
        { period: "1919 – 1925", title: "Đấu tranh tự phát", description: "Các cuộc bãi công lẻ tẻ, chủ yếu đòi quyền lợi kinh tế" },
        { period: "1926 – 1929", title: "Chuyển dần sang tự giác", description: "Phong trào có liên kết giữa nhiều nhà máy, nhiều địa phương" },
        { period: "Tháng 2 năm 1930", title: "Đảng Cộng sản Việt Nam ra đời", description: "Hợp nhất ba tổ chức cộng sản" },
        { period: "1930 – 1931", title: "Phong trào Xô viết Nghệ – Tĩnh", description: "Đỉnh cao là các chính quyền Xô viết ở nông thôn" },
        { period: "1936 – 1939", title: "Phong trào dân chủ", description: "Kết hợp đấu tranh công khai và bí mật, hợp pháp và bất hợp pháp" },
      ],
    },
  },
  cause_effect_matrix: {
    short: {
      type: "cause_effect_matrix",
      left_title: "Nguyên nhân",
      right_title: "Hệ quả",
      rows: [{ left: "Cung vượt cầu", right: "Giá giảm" }],
    },
    long: {
      type: "cause_effect_matrix",
      mode: "contrast",
      left_title: "Quan điểm của trường phái trọng cầu",
      right_title: "Quan điểm của trường phái trọng cung",
      rows: [
        { left: "Suy thoái xảy ra khi tổng cầu giảm, doanh nghiệp không bán được hàng nên cắt việc làm", right: "Suy thoái xảy ra khi chi phí và thuế cao khiến doanh nghiệp không muốn sản xuất" },
        { left: "Nhà nước nên tăng chi tiêu công để kéo cầu lên", right: "Nhà nước nên giảm thuế và bớt quy định để khuyến khích đầu tư" },
        { left: "Chấp nhận bội chi ngân sách trong ngắn hạn", right: "Ưu tiên cân đối ngân sách và ổn định giá" },
        { left: "Tác động nhanh nhưng dễ gây lạm phát", right: "Tác động chậm, cần nhiều năm mới thấy kết quả" },
      ],
    },
  },
  source_quote: {
    short: {
      type: "source_quote",
      quote: "Không có gì quý hơn độc lập, tự do.",
      attribution: "Hồ Chí Minh, 1966",
      source_section_id: "sec_04",
    },
    long: {
      type: "source_quote",
      quote:
        "Ở nước Cộng hòa xã hội chủ nghĩa Việt Nam, các quyền con người, quyền công dân về chính trị, dân sự, kinh tế, văn hóa, xã hội được công nhận, tôn trọng, bảo vệ, bảo đảm theo Hiến pháp và pháp luật.\nQuyền con người, quyền công dân chỉ có thể bị hạn chế theo quy định của luật trong trường hợp cần thiết vì lý do quốc phòng, an ninh quốc gia, trật tự, an toàn xã hội, đạo đức xã hội, sức khỏe của cộng đồng.",
      attribution: "Điều 14, Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam năm 2013",
      source_section_id: "sec_02",
    },
  },
};
