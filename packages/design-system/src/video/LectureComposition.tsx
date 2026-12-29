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
  type RenderOptions,
  type SlideDeckSpec,
  type SlideSpec,
} from "../types";
import {
  SlideCanvas,
  elementMotion,
  subtitleAt,
  subtitleCues,
  type SlideMotionState,
} from "../components";
import { buildSceneTimeline } from "./timeline";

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
      ...elementMotion(frame, durationFrames, fps),
    };
  }

  const cues = React.useMemo(
    () =>
      options.video.include_subtitles
        ? subtitleCues(slide, durationFrames / fps)
        : [],
    [options.video.include_subtitles, slide, durationFrames, fps]
  );

  const activeSubtitle = options.video.include_subtitles
    ? subtitleAt(cues, frame / fps)
    : null;

  const renderFormulaHtml = React.useCallback((latex: string, inline = false) => {
    try {
      return katex.renderToString(latex, { displayMode: !inline, throwOnError: false });
    } catch {
      return null;
    }
  }, []);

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
        reserveSubtitleSpace={options.video.include_subtitles}
        motion={motion}
        renderImage={renderImage}
        renderFormulaHtml={renderFormulaHtml}
      />
    </AbsoluteFill>
  );
}

export interface LectureCompositionProps {
  deck: SlideDeckSpec;
  options?: RenderOptions;
}

export function LectureComposition({
  deck,
  options = DEFAULT_RENDER_OPTIONS,
}: LectureCompositionProps) {
  const { fps } = useVideoConfig();
  const segments = buildSceneTimeline(deck.slides, fps);

  return (
    <AbsoluteFill>
      {segments.map((segment) => {
        const slide = deck.slides[segment.index];
        return (
          <Sequence
            key={segment.slideId}
            from={segment.from}
            durationInFrames={segment.durationInFrames}
          >
            <SlideScene
              slide={slide}
              deck={deck}
              totalSlides={deck.slides.length}
              durationFrames={segment.durationInFrames}
              options={options}
            />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
}
