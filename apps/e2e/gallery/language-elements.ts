/** Khối mẫu nhóm Ngoại ngữ và khối dùng chung (PR-DS-07), mỗi loại một bản ngắn và một bản dài. */
const tex = String.raw;

export const LANGUAGE_ELEMENTS: Record<string, { short: object; long: object }> = {
  vocab_card: {
    short: {
      type: "vocab_card",
      items: [
        {
          term: "schedule",
          part_of_speech: "n",
          ipa: "/ˈʃedjuːl/",
          meaning: "lịch trình, thời gian biểu",
          example: "What is your schedule for today?",
        },
      ],
    },
    long: {
      type: "vocab_card",
      items: [
        { term: "environmentally friendly", part_of_speech: "adj phrase", ipa: "/ɪnˌvaɪrənˈmentəli ˈfrendli/", meaning: "thân thiện với môi trường, ít gây hại cho tự nhiên", example: "More and more families choose environmentally friendly products for their homes." },
        { term: "think", part_of_speech: "v", ipa: "/θɪŋk/", meaning: "suy nghĩ, cho rằng", example: "I think we should leave early to avoid the traffic." },
        { term: "breathe", part_of_speech: "v", ipa: "/briːð/", meaning: "hít thở", example: "It is hard to breathe when the air is polluted." },
        { term: "biodiversity", part_of_speech: "n", ipa: "/ˌbaɪəʊdaɪˈvɜːsəti/", meaning: "đa dạng sinh học, sự phong phú của các loài", example: "Rainforests are famous for their biodiversity." },
        { term: "deforestation", part_of_speech: "n", ipa: "/ˌdiːˌfɒrɪˈsteɪʃn/", meaning: "nạn phá rừng", example: "Deforestation leads to floods and landslides." },
        { term: "renewable", part_of_speech: "adj", ipa: "/rɪˈnjuːəbl/", meaning: "có thể tái tạo", example: "Wind and sunlight are renewable sources of energy." },
      ],
    },
  },
  grammar_pattern: {
    short: {
      type: "grammar_pattern",
      slots: [
        { text: "S", role: "Chủ ngữ" },
        { text: "have / has + V3", role: "Động từ", highlight: true },
        { text: "since + mốc thời gian" },
      ],
      example: "She has lived here since 2015.",
    },
    long: {
      type: "grammar_pattern",
      title: "Câu điều kiện loại 3: điều không có thật trong quá khứ",
      slots: [
        { text: "If" },
        { text: "S", role: "Chủ ngữ mệnh đề điều kiện" },
        { text: "had + V3 / V-ed", role: "Quá khứ hoàn thành", highlight: true },
        { text: "," },
        { text: "S", role: "Chủ ngữ mệnh đề chính" },
        { text: "would / could / might + have + V3 / V-ed", role: "Kết quả không xảy ra", highlight: true },
      ],
      example: "If they had checked the weather forecast before leaving, they would not have been caught in the storm.",
      note: "Đảo hai mệnh đề thì bỏ dấu phẩy. Không dùng would trong mệnh đề chứa if.",
    },
  },
  dialogue_bubbles: {
    short: {
      type: "dialogue_bubbles",
      turns: [
        { speaker: "Lan", text: "How long have you lived here?" },
        { speaker: "Tom", text: "I have lived here for ten years." },
      ],
    },
    long: {
      type: "dialogue_bubbles",
      context: "Lan gặp một du khách đang tìm đường ở gần Hồ Hoàn Kiếm vào giờ cao điểm",
      turns: [
        { speaker: "Tourist", text: "Excuse me, could you tell me how to get to the Temple of Literature?", translation: "Xin lỗi, bạn chỉ giúp tôi đường tới Văn Miếu được không?" },
        { speaker: "Lan", text: "Sure! It is about two kilometres from here. You can take a bus or walk along Trang Thi Street.", translation: "Được chứ! Cách đây khoảng hai cây số. Bạn có thể đi xe buýt hoặc đi bộ theo phố Tràng Thi." },
        { speaker: "Tourist", text: "Is it far to walk in this weather?", translation: "Thời tiết này đi bộ có xa không?" },
        { speaker: "Lan", text: "It takes around twenty-five minutes, but there are plenty of trees along the way.", translation: "Mất khoảng hai mươi lăm phút, nhưng dọc đường có nhiều cây." },
      ],
    },
  },
  error_correction_pair: {
    short: {
      type: "error_correction_pair",
      pairs: [{ incorrect: "He go to school by bus.", correct: "He goes to school by bus." }],
    },
    long: {
      type: "error_correction_pair",
      title: "Lỗi hay gặp khi dùng thì hiện tại hoàn thành",
      pairs: [
        { incorrect: "I have seen that film yesterday with my classmates.", correct: "I saw that film yesterday with my classmates.", explanation: "Có mốc thời gian đã kết thúc (yesterday) thì dùng quá khứ đơn." },
        { incorrect: "She has been knowing him since they were children.", correct: "She has known him since they were children.", explanation: "Động từ chỉ trạng thái như know không dùng ở dạng tiếp diễn." },
        { incorrect: "We have lived in this neighbourhood since ten years.", correct: "We have lived in this neighbourhood for ten years.", explanation: "Khoảng thời gian đi với for, mốc thời gian đi với since." },
      ],
    },
  },
};

export const GENERAL_ELEMENTS: Record<string, { short: object; long: object }> = {
  objective_list: {
    short: {
      type: "objective_list",
      items: [
        { text: "Phát biểu được định luật II Newton", bloom_level: "remember" },
        { text: "Tính được gia tốc từ $F = ma$", bloom_level: "apply" },
      ],
    },
    long: {
      type: "objective_list",
      title: "Sau bài học này, học sinh có thể",
      items: [
        { text: tex`Nêu được mối liên hệ giữa hợp lực $\vec{F}$, khối lượng $m$ và gia tốc $\vec{a}$`, bloom_level: "remember" },
        { text: "Giải thích được vì sao xe chở nặng cần quãng đường phanh dài hơn xe không chở hàng", bloom_level: "understand" },
        { text: tex`Vận dụng được công thức $a = \frac{F}{m}$ cho vật trượt trên mặt phẳng nghiêng có ma sát`, bloom_level: "apply" },
        { text: "So sánh được chuyển động của hai vật khi chịu cùng một lực nhưng khác khối lượng", bloom_level: "analyze" },
        { text: "Tự thiết kế được một thí nghiệm đơn giản để kiểm chứng định luật" },
      ],
    },
  },
  key_takeaways: {
    short: { type: "key_takeaways", items: ["Gia tốc cùng hướng với hợp lực", "Hợp lực tính bằng $F = ma$"] },
    long: {
      type: "key_takeaways",
      title: "Ba điều cần nhớ trước khi làm bài tập",
      items: [
        tex`Hợp lực bằng không thì vật giữ nguyên trạng thái: $\sum \vec{F} = \vec{0}$ kéo theo $\vec{a} = \vec{0}$`,
        "Khối lượng là số đo mức quán tính, không đổi khi đưa vật lên Mặt Trăng, còn trọng lượng thì đổi",
        tex`Luôn đổi về đơn vị chuẩn trước khi thay số: $1\,\text{N} = 1\,\text{kg} \cdot \text{m/s}^2$`,
        "Vẽ đủ các lực tác dụng lên vật rồi mới viết phương trình",
      ],
    },
  },
  mini_quiz: {
    short: {
      type: "mini_quiz",
      question: "Vật $2$ kg chịu hợp lực $10$ N thì gia tốc bằng bao nhiêu?",
      options: ["$2$ m/s²", "$5$ m/s²", "$20$ m/s²"],
      correct_index: 1,
      explanation: "$a = F / m = 5$ m/s²",
    },
    long: {
      type: "mini_quiz",
      question: tex`Một xe khối lượng $m = 1200$ kg đang chạy với tốc độ $v = 20$ m/s thì phanh gấp và dừng lại sau quãng đường $s = 40$ m. Lực hãm trung bình tác dụng lên xe có độ lớn bằng bao nhiêu?`,
      options: [
        tex`$F = \frac{mv^2}{2s} = 6000$ N, ngược chiều chuyển động của xe`,
        tex`$F = \frac{mv}{s} = 600$ N, ngược chiều chuyển động của xe`,
        tex`$F = mg = 12000$ N, hướng thẳng đứng xuống dưới`,
        "Không tính được vì đề bài chưa cho thời gian phanh",
      ],
      correct_index: 0,
      explanation: tex`Từ $v^2 = 2as$ suy ra $a = \frac{v^2}{2s} = 5$ m/s², rồi $F = ma = 6000$ N`,
    },
  },
};
