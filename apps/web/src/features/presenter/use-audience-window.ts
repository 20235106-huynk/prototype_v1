"use client";

/** Mở và đồng bộ cửa sổ học sinh qua BroadcastChannel. */
import { useCallback, useEffect, useRef, useState } from "react";
import type { SlideDeckSpec } from "@lecture/design-system";
import { indexAfterKey, isAnswerKey, toAudienceDeck } from "./presenting";

export type PresenterChannelMessage =
  | { type: "ready" }
  | { type: "closed" }
  | { type: "key"; key: string }
  | {
      type: "deck";
      deck: SlideDeckSpec;
      showCitations: boolean;
      slideIndex: number;
      answerShown: boolean;
    }
  | { type: "index"; slideIndex: number; answerShown: boolean };

export function presentChannelName(lectureId: string): string {
  return `present:${lectureId}`;
}

export interface UseAudienceWindowOptions {
  lectureId: string;
  deck: SlideDeckSpec | null;
  slideIndex: number;
  answerShown: boolean;
  showCitations: boolean;
  onSlideIndexChange: (index: number) => void;
  onToggleAnswer: () => void;
}

export function useAudienceWindow({
  lectureId,
  deck,
  slideIndex,
  answerShown,
  showCitations,
  onSlideIndexChange,
  onToggleAnswer,
}: UseAudienceWindowOptions) {
  const [isOpen, setIsOpen] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const winRef = useRef<Window | null>(null);
  const channelRef = useRef<BroadcastChannel | null>(null);
  const lastDeckRef = useRef<SlideDeckSpec | null>(null);
  const lastCitationsRef = useRef<boolean | null>(null);

  const stateRef = useRef({
    deck,
    slideIndex,
    answerShown,
    showCitations,
    onSlideIndexChange,
    onToggleAnswer,
  });
  stateRef.current = {
    deck,
    slideIndex,
    answerShown,
    showCitations,
    onSlideIndexChange,
    onToggleAnswer,
  };

  const sendDeck = useCallback(() => {
    const channel = channelRef.current;
    const currentDeck = stateRef.current.deck;
    if (!channel || !currentDeck) return;
    lastDeckRef.current = currentDeck;
    lastCitationsRef.current = stateRef.current.showCitations;
    channel.postMessage({
      type: "deck",
      deck: toAudienceDeck(currentDeck),
      showCitations: stateRef.current.showCitations,
      slideIndex: stateRef.current.slideIndex,
      answerShown: stateRef.current.answerShown,
    } satisfies PresenterChannelMessage);
  }, []);

  const sendIndex = useCallback((index: number, reveal: boolean) => {
    const channel = channelRef.current;
    if (!channel) return;
    channel.postMessage({
      type: "index",
      slideIndex: index,
      answerShown: reveal,
    } satisfies PresenterChannelMessage);
  }, []);

  useEffect(() => {
    if (typeof BroadcastChannel === "undefined") return;
    const channel = new BroadcastChannel(presentChannelName(lectureId));
    channelRef.current = channel;

    channel.onmessage = (event: MessageEvent<PresenterChannelMessage>) => {
      const msg = event.data;
      if (!msg || typeof msg !== "object") return;
      if (msg.type === "ready") {
        setIsOpen(true);
        setBlocked(false);
        sendDeck();
      } else if (msg.type === "closed") {
        winRef.current = null;
        setIsOpen(false);
      } else if (msg.type === "key") {
        const currentDeck = stateRef.current.deck;
        if (!currentDeck) return;
        if (isAnswerKey(msg.key)) {
          stateRef.current.onToggleAnswer();
          return;
        }
        const next = indexAfterKey(msg.key, stateRef.current.slideIndex, currentDeck.slides.length);
        if (next !== null) {
          stateRef.current.onSlideIndexChange(next);
        }
      }
    };

    return () => {
      channel.close();
      channelRef.current = null;
    };
  }, [lectureId, sendDeck]);

  useEffect(() => {
    if (!isOpen || !deck) return;
    if (lastDeckRef.current !== deck || lastCitationsRef.current !== showCitations) {
      sendDeck();
    } else {
      sendIndex(slideIndex, answerShown);
    }
  }, [isOpen, deck, showCitations, slideIndex, answerShown, sendDeck, sendIndex]);

  useEffect(() => {
    if (!isOpen) return;
    const timer = window.setInterval(() => {
      if (winRef.current && winRef.current.closed) {
        winRef.current = null;
        setIsOpen(false);
      }
    }, 600);
    return () => window.clearInterval(timer);
  }, [isOpen]);

  const openAudienceWindow = useCallback(() => {
    if (typeof window === "undefined") return false;
    if (winRef.current && !winRef.current.closed) {
      winRef.current.focus();
      setIsOpen(true);
      setBlocked(false);
      sendDeck();
      return true;
    }

    const win = window.open(
      `/present/${lectureId}/screen`,
      `present_screen_${lectureId}`,
      "popup,width=1280,height=720"
    );
    if (!win || win.closed) {
      winRef.current = null;
      setIsOpen(false);
      setBlocked(true);
      return false;
    }

    winRef.current = win;
    setIsOpen(true);
    setBlocked(false);
    win.focus();
    return true;
  }, [lectureId, sendDeck]);

  return {
    isOpen,
    blocked,
    openAudienceWindow,
  };
}
