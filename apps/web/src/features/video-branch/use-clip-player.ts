"use client";

/** Phát giọng đọc của một câu hoặc cả cảnh, mỗi lúc chỉ một đoạn. */
import { useCallback, useEffect, useRef, useState } from "react";
import type { SlideCaption } from "@lecture/design-system";

export interface Clip {
  /** Mã để biết đoạn nào đang phát. */
  key: string;
  url: string;
  start?: number | null;
  /** Để trống thì phát tới hết file. */
  end?: number | null;
  /** Mốc từng câu trong đoạn, để biết đang đọc tới câu nào. */
  cues?: readonly SlideCaption[] | null;
}

export interface PlayingClip {
  key: string;
  /** Chữ của câu đang đọc, null khi không có mốc. */
  text: string | null;
}

export interface ClipPlayer {
  playing: PlayingClip | null;
  play: (clip: Clip) => void;
  stop: () => void;
}

export function useClipPlayer(onError: () => void): ClipPlayer {
  const [playing, setPlaying] = useState<PlayingClip | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const onErrorRef = useRef(onError);
  useEffect(() => {
    onErrorRef.current = onError;
  });

  const stop = useCallback(() => {
    const audio = audioRef.current;
    audioRef.current = null;
    audio?.pause();
    setPlaying(null);
  }, []);

  const play = useCallback(
    ({ key, url, start, end, cues }: Clip) => {
      stop();
      const audio = new Audio(url);
      audioRef.current = audio;
      const isCurrent = () => audioRef.current === audio;
      const follow = () => {
        if (!isCurrent()) return;
        const time = audio.currentTime;
        if (end != null && time >= end) {
          stop();
          return;
        }
        // Trong khoảng nghỉ thì giữ câu vừa đọc xong.
        const text = cues?.findLast((cue) => cue.start <= time)?.text ?? null;
        setPlaying((old) => (old?.key === key && old.text === text ? old : { key, text }));
      };
      // timeupdate chỉ báo khoảng 4 lần mỗi giây nên xem thêm theo từng khung hình,
      // để không lấn sang câu sau. Tab chạy nền thì không có khung hình, còn timeupdate lo.
      const watch = () => {
        follow();
        if (isCurrent()) requestAnimationFrame(watch);
      };
      audio.addEventListener("timeupdate", follow);
      audio.addEventListener("ended", () => isCurrent() && stop());
      audio.addEventListener("error", () => {
        if (!isCurrent()) return;
        stop();
        onErrorRef.current();
      });
      if (start) audio.currentTime = start;
      setPlaying({ key, text: null });
      audio
        .play()
        .then(() => requestAnimationFrame(watch))
        // Trình duyệt chặn tự phát sau khi chờ lâu: câu đã có giọng, giáo viên bấm nghe là được.
        .catch(() => isCurrent() && stop());
    },
    [stop]
  );

  useEffect(() => stop, [stop]);

  return { playing, play, stop };
}
