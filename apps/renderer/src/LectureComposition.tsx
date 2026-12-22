import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import katex from "katex";
import {
  DEFAULT_RENDER_OPTIONS,
  SlideCanvas,
  type RenderOptions,
  type SlideDeckSpec,
  type SlideMotionState,
  type SlideSpec,
} from "@lecture/design-system";

// TODO(PR-AI-04): Chỉ còn là phương án dự phòng khi slide không có captions.
function splitSubtitleChunks(script: string, maxChars = 95): string[] {
  const cleaned = (script || "").trim();
  if (!cleaned) return [];
  const sentences = cleaned
    .split(/(?<=[.!?…。])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

  const chunks: string[] = [];
  for (const sentence of sentences) {
    if (sentence.length <= maxChars) {
      chunks.push(sentence);
    } else {
      const words = sentence.split(/\s+/);
      let current = "";
      for (const w of words) {
        if ((current + " " + w).trim().length > maxChars && current) {
          chunks.push(current.trim());
          current = w;
        } else {
          current = (current + " " + w).trim();
        }
      }
      if (current) chunks.push(current);
    }
  }
  return chunks;
}

function SlideScene({
  slide,
  deck,
  totalSlides,
  durationFrames,
  options,
}: {
  slide: SlideSpec;
  deck: SlideDeckSpec;
  totalSlides: number;
  durationFrames: number;
  options: RenderOptions;
}) {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  const animStyle = options.video.animation_style;
  // TODO(PR-DS-08): Chế độ "smooth": hiện lần lượt từng bước, mốc, lượt thoại; mini_quiz lộ đáp án
  //   ở 30% cuối. Chế độ "none": hiện đủ ngay.
  let motion: SlideMotionState;

  if (animStyle === "none") {
    motion = {
      headerOpacity: 1,
      headerTranslateY: 0,
      contentOpacity: 1,
      getItemOpacity: () => 1,
    };
  } else if (animStyle === "minimal") {
    const fade = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: "clamp" });
    motion = {
      headerOpacity: fade,
      headerTranslateY: 0,
      contentOpacity: fade,
      getItemOpacity: () => fade,
    };
  } else {
    const headerEnter = spring({ frame, fps, config: { damping: 18, stiffness: 120 } });
    const headerY = interpolate(headerEnter, [0, 1], [28, 0]);
    const contentOpacity = interpolate(frame, [5, 20], [0, 1], { extrapolateRight: "clamp" });
    motion = {
      headerOpacity: headerEnter,
      headerTranslateY: headerY,
      contentOpacity,
      getItemOpacity: (i: number) =>
        interpolate(frame, [8 + i * 7, 20 + i * 7], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        }),
    };
  }

  const subtitleChunks = React.useMemo(
    () => (options.video.include_subtitles ? splitSubtitleChunks(slide.narration_script) : []),
    [options.video.include_subtitles, slide.narration_script]
  );

  // TODO(PR-AI-04): Có slide.captions thì chọn câu theo currentTime = frame / fps.
  let activeSubtitle: string | null = null;
  if (subtitleChunks.length > 0 && durationFrames > 0) {
    const progressRatio = Math.min(0.999, Math.max(0, frame / durationFrames));
    const idx = Math.floor(progressRatio * subtitleChunks.length);
    activeSubtitle = subtitleChunks[idx] ?? null;
  }

  const renderFormulaHtml = React.useCallback((latex: string) => {
    try {
      return katex.renderToString(latex, { displayMode: true, throwOnError: false });
    } catch {
      return null;
    }
  }, []);

  // TODO(PR-PIPE-08): Truyền chế độ video cho SlideCanvas để ẩn khung chờ hình và dàn lại chữ.
  const renderImage = React.useCallback(
    (src: string, alt: string, style: React.CSSProperties) => (
      <Img src={src} alt={alt} style={style} />
    ),
    []
  );

  return (
    <AbsoluteFill>
      {slide.audio_url && <Audio src={slide.audio_url} />}
      <SlideCanvas
        slide={slide}
        deck={deck}
        totalSlides={totalSlides}
        width={width}
        height={height}
        showCitations={options.slide.show_citations}
        subtitleText={activeSubtitle}
        motion={motion}
        renderImage={renderImage}
        renderFormulaHtml={renderFormulaHtml}
      />
    </AbsoluteFill>
  );
};

export interface LectureCompositionProps {
  deck: SlideDeckSpec;
  options?: RenderOptions;
}

export function LectureComposition({
  deck,
  options = DEFAULT_RENDER_OPTIONS,
}: LectureCompositionProps) {
  const { fps } = useVideoConfig();
  let offsetFrames = 0;

  return (
    <AbsoluteFill>
      {deck.slides.map((slide) => {
        const durationFrames = Math.max(
          fps * 2,
          Math.round((slide.estimated_duration_sec || 6) * fps)
        );
        const from = offsetFrames;
        offsetFrames += durationFrames;
        return (
          <Sequence key={slide.slide_number} from={from} durationInFrames={durationFrames}>
            <SlideScene
              slide={slide}
              deck={deck}
              totalSlides={deck.slides.length}
              durationFrames={durationFrames}
              options={options}
            />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
