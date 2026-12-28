/** Khối mẫu nhóm Toán – Lý – Hóa – Kỹ thuật (PR-DS-04), mỗi loại một bản ngắn và một bản dài. */
const tex = String.raw;

export const STEM_ELEMENTS: Record<string, { short: object; long: object }> = {
  theorem_box: {
    short: {
      type: "theorem_box",
      kind: "law",
      title: "Định luật II Newton",
      hypothesis: tex`Vật khối lượng $m$ chịu hợp lực $\vec{F}$`,
      conclusion: tex`Vật thu gia tốc $\vec{a}$ cùng hướng với hợp lực`,
      formula_latex: tex`\vec{F} = m\vec{a}`,
    },
    long: {
      type: "theorem_box",
      kind: "theorem",
      label: "Định lý cosin",
      title: "Quan hệ giữa ba cạnh và một góc của tam giác bất kỳ, kể cả tam giác tù",
      hypothesis: tex`Tam giác $ABC$ có $BC = a$, $CA = b$, $AB = c$; góc $A$ xen giữa hai cạnh $b$ và $c$, có thể nhọn, vuông hoặc tù, và ba cạnh đo cùng một đơn vị độ dài`,
      conclusion: tex`Bình phương một cạnh bằng tổng bình phương hai cạnh kia trừ đi hai lần tích của chúng với cosin góc xen giữa; khi $A = 90^\circ$ ta được lại định lý Pytago $a^2 = b^2 + c^2$`,
      formula_latex: tex`\cos A = \frac{b^2 + c^2 - a^2}{2bc}`,
    },
  },
  formula_legend: {
    short: {
      type: "formula_legend",
      formula_latex: "F = ma",
      items: [
        { symbol: "F", meaning: "Hợp lực", unit: "N" },
        { symbol: "m", meaning: "Khối lượng", unit: "kg" },
        { symbol: "a", meaning: "Gia tốc", unit: "m/s^2" },
      ],
    },
    long: {
      type: "formula_legend",
      formula_latex: tex`x = A\cos\left(\omega t + \varphi\right), \quad T = \frac{2\pi}{\omega}`,
      caption: "Phương trình dao động điều hòa, gốc tọa độ ở vị trí cân bằng",
      items: [
        { symbol: "x", meaning: "Li độ, tính từ vị trí cân bằng $O$", unit: "m" },
        { symbol: "A", meaning: "Biên độ, giá trị lớn nhất của li độ, luôn dương", unit: "m" },
        { symbol: tex`\omega`, meaning: "Tần số góc, phụ thuộc cấu tạo của hệ", unit: "rad/s" },
        { symbol: "t", meaning: "Thời điểm đang xét", unit: "s" },
        { symbol: tex`\varphi`, meaning: "Pha ban đầu, phụ thuộc cách chọn gốc thời gian", unit: "rad" },
        { symbol: tex`\omega t + \varphi`, meaning: "Pha của dao động ở thời điểm $t$", unit: "rad" },
        { symbol: "T", meaning: "Chu kì, thời gian thực hiện một dao động", unit: "s" },
        { symbol: tex`\pi`, meaning: "Hằng số, xấp xỉ 3,14" },
      ],
    },
  },
  step_derivation: {
    short: {
      type: "step_derivation",
      steps: [
        { expression: "2x + 3 = 7", is_latex: true },
        { expression: "2x = 4", is_latex: true, note: "Trừ hai vế cho $3$" },
        { expression: "x = 2", is_latex: true, note: "Chia hai vế cho $2$" },
      ],
    },
    long: {
      type: "step_derivation",
      title: "Giải phương trình bậc hai bằng cách tách thành bình phương",
      steps: [
        { expression: "ax^2 + bx + c = 0", is_latex: true },
        { expression: tex`x^2 + \frac{b}{a}x + \frac{c}{a} = 0`, is_latex: true, note: tex`Chia hai vế cho $a$, vì $a \neq 0$` },
        { expression: tex`\left(x + \frac{b}{2a}\right)^2 = \frac{b^2 - 4ac}{4a^2}`, is_latex: true, note: "Thêm bớt để vế trái thành bình phương của một tổng" },
        { label: "Xét dấu", expression: tex`Nếu $\Delta = b^2 - 4ac < 0$ thì vế phải âm nên phương trình vô nghiệm`, note: "Bình phương không bao giờ âm" },
        { expression: tex`x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}`, is_latex: true, note: "Lấy căn hai vế rồi chuyển vế" },
      ],
    },
  },
  pitfall_alert: {
    short: {
      type: "pitfall_alert",
      title: "Quên đổi đơn vị",
      mistake: "Thay $m = 500$ g thẳng vào công thức",
      fix: "Đổi về $m = 0{,}5$ kg trước khi tính",
    },
    long: {
      type: "pitfall_alert",
      severity: "danger",
      title: "Chia hai vế cho một biểu thức có thể bằng không",
      mistake: tex`Từ $x(x - 2) = 3x$ chia hai vế cho $x$ để được $x - 2 = 3$, rồi kết luận phương trình chỉ có một nghiệm $x = 5$ và bỏ mất nghiệm $x = 0$`,
      fix: tex`Chuyển hết về một vế rồi đặt nhân tử chung: $x(x - 5) = 0$, sau đó xét từng thừa số bằng không để được đủ hai nghiệm $x = 0$ và $x = 5$`,
    },
  },
};
