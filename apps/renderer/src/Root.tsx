import React from "react";
import { Composition, registerRoot } from "remotion";
import "katex/dist/katex.min.css";
import {
  DEFAULT_RENDER_OPTIONS,
  SLIDE_THEME_PRESETS,
  type SlideDeckSpec,
} from "@lecture/design-system";
import { LectureComposition, type LectureCompositionProps } from "./LectureComposition";

const DEFAULT_DECK: SlideDeckSpec = {
  deck_title: "AI Lecture Studio",
  subject_pack: "general",
  pedagogical_framework: "Bloom's Taxonomy",
  target_audience: "Sinh viên / Người học",
  learning_objectives: [],
  theme: SLIDE_THEME_PRESETS.academic_dark,
  slides: [
    {
      slide_id: "intro",
      slide_number: 1,
      layout: "title",
      grounding_status: "grounded",
      grounding_issues: [],
      teacher_edited: false,
      teacher_reviewed: false,
      narration_edited: false,
      title: "AI Lecture Studio",
      bullets: [],
      left_column: [],
      right_column: [],
      speaker_notes: "",
      narration_script: "Xin chào mừng đến với AI Lecture Studio.",
      source_section_ids: [],
      source_citations: [],
      estimated_duration_sec: 4,
    },
  ],
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="LectureVideo"
      component={LectureComposition as unknown as React.FC<Record<string, unknown>>}
      durationInFrames={120}
      fps={30}
      width={1920}
      height={1080}
      defaultProps={{
        deck: DEFAULT_DECK,
        options: DEFAULT_RENDER_OPTIONS,
      }}
      calculateMetadata={({ props }) => {
        const typed = props as unknown as LectureCompositionProps;
        const fps = 30;
        const resolution = typed.options?.video?.resolution ?? "1080p";
        const width = resolution === "720p" ? 1280 : 1920;
        const height = resolution === "720p" ? 720 : 1080;
        const totalSec = typed.deck.slides.reduce(
          (acc, s) => acc + Math.max(2, s.estimated_duration_sec || 6),
          0
        );
        return {
          durationInFrames: Math.max(fps * 2, Math.round(totalSec * fps)),
          fps,
          width,
          height,
        };
      }}
    />
  );
};

registerRoot(RemotionRoot);
