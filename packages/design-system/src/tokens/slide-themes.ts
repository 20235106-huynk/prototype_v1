import rawThemes from "./themes.json";
import type {
  BloomLevel,
  LectureOutputMode,
  SlideLayout,
  SlideThemeName,
  SlideThemePreset,
  ThemeTokens,
} from "../types/slide";

export const SLIDE_THEME_PRESETS = rawThemes as Record<SlideThemeName, SlideThemePreset>;

export const SLIDE_THEME_LIST: SlideThemePreset[] = Object.values(SLIDE_THEME_PRESETS);

export function resolveSlideTheme(
  themeOrName?: Partial<ThemeTokens> | SlideThemeName | null,
  fallbackName: SlideThemeName = "academic_dark"
): SlideThemePreset {
  if (!themeOrName) {
    return SLIDE_THEME_PRESETS[fallbackName];
  }
  if (typeof themeOrName === "string") {
    return SLIDE_THEME_PRESETS[themeOrName] ?? SLIDE_THEME_PRESETS[fallbackName];
  }
  const baseName =
    themeOrName.name && themeOrName.name in SLIDE_THEME_PRESETS
      ? themeOrName.name
      : fallbackName;
  const preset = SLIDE_THEME_PRESETS[baseName];
  return {
    ...preset,
    ...themeOrName,
    name: baseName,
  };
}

export const SLIDE_LAYOUT_META: Record<
  SlideLayout,
  { label: string; badge: string; description: string }
> = {
  title: {
    label: "Mở đầu (Title)",
    badge: "Bìa",
    description: "Slide tiêu đề mở đầu chương hoặc bài giảng",
  },
  bullets: {
    label: "Ý chính (Bullets)",
    badge: "Lý thuyết",
    description: "Trình bày danh sách luận điểm cốt lõi",
  },
  two_column: {
    label: "Hai cột (Two Column)",
    badge: "So sánh",
    description: "Đối chiếu lý thuyết - thực hành hoặc ưu - nhược điểm",
  },
  image_split: {
    label: "Chữ + Ảnh AI (Split)",
    badge: "Trực quan",
    description: "Luận điểm bên trái kết hợp sơ đồ/hình ảnh AI bên phải",
  },
  visual_focus: {
    label: "Trọng tâm Hình ảnh",
    badge: "Sơ đồ",
    description: "Tập trung giải thích sơ đồ hoặc hình minh họa lớn",
  },
  formula_walkthrough: {
    label: "Công thức Toán/STEM",
    badge: "KaTeX",
    description: "Trình bày định lý/phương trình LaTeX kèm giải nghĩa",
  },
  code_walkthrough: {
    label: "Phân tích Mã nguồn",
    badge: "Code",
    description: "Hiển thị khối mã nguồn kèm phân tích từng bước",
  },
  summary: {
    label: "Tổng kết & Ôn tập",
    badge: "Chốt bài",
    description: "Hệ thống hóa chuẩn đầu ra và câu hỏi tự kiểm tra",
  },
};

export const BLOOM_LEVEL_META: Record<
  BloomLevel,
  { label: string; order: number }
> = {
  remember: { label: "Nhận biết", order: 1 },
  understand: { label: "Thông hiểu", order: 2 },
  apply: { label: "Vận dụng", order: 3 },
  analyze: { label: "Phân tích", order: 4 },
  evaluate: { label: "Đánh giá", order: 5 },
  create: { label: "Sáng tạo", order: 6 },
};

// TODO(PR-FE-10): Xóa hàm này; web lấy chi phí từ /estimate.
export function estimateLectureCredits(params: {
  outputMode: LectureOutputMode;
  includeImages: boolean;
  targetSlideCount?: number;
  costSlides?: number;
  costVideo?: number;
  costImagePerSlide?: number;
}): number {
  const {
    outputMode,
    includeImages,
    targetSlideCount = 6,
    costSlides = 10,
    costVideo = 25,
    costImagePerSlide = 2,
  } = params;
  const base = outputMode === "video" ? costVideo : costSlides;
  if (!includeImages) return base;
  const estimatedIllustratedSlides = Math.max(1, Math.min(10, Math.ceil(targetSlideCount * 0.5)));
  return base + estimatedIllustratedSlides * costImagePerSlide;
}
