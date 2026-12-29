"use client";

/** Màn hình chiếu cho học sinh: chỉ hiện slide, bấm để phóng toàn màn hình. */
import React, { useEffect, useState } from "react";
import type { SlideDeckSpec } from "@lecture/design-system";
import { renderFormulaHtml } from "@/lib/formula";
import { indexAfterKey, isAnswerKey } from "./presenting";
import { SlideStage } from "./SlideStage";
import { presentChannelName, type PresenterChannelMessage } from "./use-audience-window";

interface AudienceState {
  deck: SlideDeckSpec;
  slideIndex: number;
  answerShown: boolean;
  showCitations: boolean;
}

export function AudienceScreen({ lectureId }: { lectureId: string }) {
  const [state, setState] = useState<AudienceState | null>(null);

  useEffect(() => {
    if (typeof BroadcastChannel === "undefined") return;
    const channel = new BroadcastChannel(presentChannelName(lectureId));

    channel.onmessage = (event: MessageEvent<PresenterChannelMessage>) => {
      const msg = event.data;
      if (!msg || typeof msg !== "object") return;
      if (msg.type === "deck") {
        setState({
          deck: msg.deck,
          slideIndex: msg.slideIndex,
          answerShown: msg.answerShown,
          showCitations: msg.showCitations,
        });
      } else if (msg.type === "index") {
        setState((prev) =>
          prev ? { ...prev, slideIndex: msg.slideIndex, answerShown: msg.answerShown } : prev
        );
      }
    };

    channel.postMessage({ type: "ready" } satisfies PresenterChannelMessage);

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      if (indexAfterKey(e.key, 1, 3) === null && !isAnswerKey(e.key)) return;
      e.preventDefault();
      channel.postMessage({ type: "key", key: e.key } satisfies PresenterChannelMessage);
    };

    const handleKeyUp = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      if (e.key === " ") {
        e.preventDefault();
      }
    };

    const handleUnload = () => {
      channel.postMessage({ type: "closed" } satisfies PresenterChannelMessage);
    };

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("keyup", handleKeyUp);
    window.addEventListener("pagehide", handleUnload);
    window.addEventListener("beforeunload", handleUnload);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("keyup", handleKeyUp);
      window.removeEventListener("pagehide", handleUnload);
      window.removeEventListener("beforeunload", handleUnload);
      channel.close();
    };
  }, [lectureId]);

  const enterFullscreen = () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    }
  };

  if (!state) {
    return (
      <main
        onClick={enterFullscreen}
        className="flex h-screen w-screen cursor-pointer items-center justify-center bg-black text-white"
      >
        <p className="text-lg text-white/80">Đang chờ màn hình giáo viên…</p>
      </main>
    );
  }

  return (
    <main onClick={enterFullscreen} className="h-screen w-screen cursor-pointer bg-black">
      <SlideStage
        deck={state.deck}
        slideIndex={state.slideIndex}
        showCitations={state.showCitations}
        revealAnswer={state.answerShown}
        renderFormulaHtml={renderFormulaHtml}
      />
    </main>
  );
}
