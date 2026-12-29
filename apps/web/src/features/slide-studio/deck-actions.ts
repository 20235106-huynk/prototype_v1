/** Các thao tác thêm, nhân bản, đổi chỗ, xóa slide (hàm thuần, không sửa tham số). */
import type { SlideDeckSpec, SlideSpec } from "@lecture/design-system";

export interface DeckActionResult {
  deck: SlideDeckSpec;
  index: number;
}

const NEW_SLIDE_PREFIX = "new-";
let newSlideSeq = 0;

export function isNewSlide(slideId: string): boolean {
  return slideId.startsWith(NEW_SLIDE_PREFIX);
}

/** Tạo mã tạm không phụ thuộc crypto.randomUUID (không có khi chạy qua HTTP). */
export function createNewSlideId(): string {
  newSlideSeq += 1;
  return `${NEW_SLIDE_PREFIX}${Date.now().toString(36)}-${newSlideSeq}`;
}

function renumberSlides(slides: SlideSpec[]): SlideSpec[] {
  return slides.map((slide, idx) => ({ ...slide, slide_number: idx + 1 }));
}

function emptySlide(slideNumber: number): SlideSpec {
  return {
    slide_id: createNewSlideId(),
    slide_number: slideNumber,
    layout: "bullets",
    title: "Slide mới",
    subtitle: null,
    bloom_level: "understand",
    bullets: [],
    left_column: [],
    right_column: [],
    formula_latex: null,
    code_block: null,
    code_language: null,
    callout: null,
    image_prompt: null,
    image_hint: null,
    elements: [],
    visual_element_id: null,
    image_key: null,
    image_source: null,
    figure: null,
    image_url: null,
    audio_key: null,
    audio_hash: null,
    audio_url: null,
    speaker_notes: "",
    narration_script: "",
    narration_source_hash: null,
    narration_edited: false,
    grounding_status: "manual",
    grounding_issues: [],
    teacher_edited: false,
    teacher_reviewed: false,
    source_section_ids: [],
    source_citations: [],
    previous_slide: null,
    estimated_duration_sec: 45,
  };
}

function cloneElements(elements: SlideSpec["elements"]): SlideSpec["elements"] {
  return elements ? structuredClone(elements) : undefined;
}

export function addSlide(deck: SlideDeckSpec, index: number): DeckActionResult {
  const insertAt = Math.min(Math.max(index + 1, 0), deck.slides.length);
  const next = [...deck.slides];
  next.splice(insertAt, 0, emptySlide(insertAt + 1));
  return {
    deck: { ...deck, slides: renumberSlides(next) },
    index: insertAt,
  };
}

export function cloneAsNewSlide(source: SlideSpec): SlideSpec {
  return {
    ...source,
    slide_id: createNewSlideId(),
    bullets: [...(source.bullets ?? [])],
    left_column: [...(source.left_column ?? [])],
    right_column: [...(source.right_column ?? [])],
    elements: cloneElements(source.elements),
    visual_element_id: null,
    image_key: null,
    image_url: null,
    image_source: null,
    figure: null,
    audio_key: null,
    audio_url: null,
    audio_hash: null,
    narration_source_hash: null,
    narration_edited: false,
    previous_slide: null,
    source_section_ids: [],
    source_citations: [],
    grounding_status: "manual",
    grounding_issues: [],
    teacher_edited: false,
    teacher_reviewed: false,
  };
}

export function duplicateSlide(deck: SlideDeckSpec, index: number): DeckActionResult {
  const source = deck.slides[index];
  if (!source) return { deck, index };

  const copy = cloneAsNewSlide(source);
  const next = [...deck.slides];
  next.splice(index + 1, 0, copy);
  return {
    deck: { ...deck, slides: renumberSlides(next) },
    index: index + 1,
  };
}

export function moveSlideTo(
  deck: SlideDeckSpec,
  fromIndex: number,
  toIndex: number
): DeckActionResult {
  const len = deck.slides.length;
  if (
    fromIndex === toIndex ||
    !Number.isInteger(fromIndex) ||
    !Number.isInteger(toIndex) ||
    fromIndex < 0 ||
    fromIndex >= len ||
    toIndex < 0 ||
    toIndex >= len
  ) {
    return { deck, index: fromIndex };
  }
  const next = [...deck.slides];
  const [moved] = next.splice(fromIndex, 1);
  next.splice(toIndex, 0, moved);
  return {
    deck: { ...deck, slides: renumberSlides(next) },
    index: toIndex,
  };
}

export function moveSlide(
  deck: SlideDeckSpec,
  index: number,
  delta: number
): DeckActionResult {
  return moveSlideTo(deck, index, index + delta);
}

export function removeSlide(deck: SlideDeckSpec, index: number): DeckActionResult {
  if (deck.slides.length <= 1 || index < 0 || index >= deck.slides.length) {
    return { deck, index };
  }
  const next = deck.slides.filter((_, idx) => idx !== index);
  return {
    deck: { ...deck, slides: renumberSlides(next) },
    index: Math.min(index, next.length - 1),
  };
}
