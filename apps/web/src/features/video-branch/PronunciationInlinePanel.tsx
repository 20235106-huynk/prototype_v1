"use client";

/** Ô chỉnh cách đọc cho một từ gắn ngay dưới lời đọc của cảnh đang chọn. */
import React, { useEffect, useMemo, useState } from "react";
import type { NarrationPreviewTrial, Pronunciation } from "@lecture/design-system";
import {
  findMatchingPronunciation,
  validatePronunciationInput,
} from "@/features/pronunciations/pronunciation-helpers";
import { errorMessage } from "@/lib/api";
import { Alert, Button, FieldLabel, Input } from "@/ui";

export interface PronunciationInlinePanelProps {
  initialTerm: string;
  pronunciations: readonly Pronunciation[];
  previewCost?: number;
  previewDisabled: boolean;
  /** Đang phát đoạn nghe thử của ô này. */
  playing: boolean;
  onStop: () => void;
  onPreview: (trial: NarrationPreviewTrial) => Promise<void>;
  onSave: (input: {
    existingId: string | null;
    term: string;
    reading: string;
  }) => Promise<void>;
  onClose: () => void;
}

export function PronunciationInlinePanel({
  initialTerm,
  pronunciations,
  previewCost = 0,
  previewDisabled,
  playing,
  onStop,
  onPreview,
  onSave,
  onClose,
}: PronunciationInlinePanelProps): React.JSX.Element {
  const initialMatch = findMatchingPronunciation(pronunciations, initialTerm);
  const [term, setTerm] = useState(initialTerm);
  const [reading, setReading] = useState(initialMatch?.reading ?? "");
  /** Lưu id của mục đã có nếu giáo viên vừa tự sửa ô "Đọc là" cho mục đó. */
  const [editedMatchId, setEditedMatchId] = useState<string | null | undefined>(undefined);
  const [previewing, setPreviewing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [serverError, setServerError] = useState("");
  const [savedMessage, setSavedMessage] = useState("");

  const matched = useMemo(
    () => findMatchingPronunciation(pronunciations, term),
    [pronunciations, term]
  );

  // Nếu danh sách cách đọc tải xong sau khi mở ô và giáo viên chưa tự gõ cho mục khớp, điền sẵn.
  useEffect(() => {
    if (matched && editedMatchId !== matched.id) {
      setReading(matched.reading ?? "");
    }
  }, [matched, editedMatchId]);

  const validation = useMemo(
    () => validatePronunciationInput(term, reading),
    [term, reading]
  );

  const handleTermChange = (nextTerm: string) => {
    setTerm(nextTerm);
    setServerError("");
    setSavedMessage("");
    const nextMatch = findMatchingPronunciation(pronunciations, nextTerm);
    if (nextMatch) {
      if (editedMatchId !== nextMatch.id) {
        setReading(nextMatch.reading ?? "");
        setEditedMatchId(undefined);
      }
    } else if (editedMatchId === undefined) {
      setReading("");
    }
  };

  const handleReadingChange = (nextReading: string) => {
    setReading(nextReading);
    setEditedMatchId(matched?.id ?? null);
    setServerError("");
    setSavedMessage("");
  };

  const handlePreview = async () => {
    if (!validation.canPreview || validation.reading === null) return;
    setPreviewing(true);
    setServerError("");
    try {
      await onPreview({ term: validation.term, reading: validation.reading });
    } catch (err) {
      setServerError(errorMessage(err));
    } finally {
      setPreviewing(false);
    }
  };

  const handleSave = async () => {
    if (!validation.canSave || validation.reading === null) return;
    setSaving(true);
    setServerError("");
    setSavedMessage("");
    try {
      await onSave({
        existingId: matched?.id ?? null,
        term: validation.term,
        reading: validation.reading,
      });
      setSavedMessage("Đã lưu. Dùng cho mọi bài của bạn.");
    } catch (err) {
      setServerError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const validationError = validation.termError ?? validation.readingError;

  return (
    <div className="space-y-3 rounded-xl border border-border bg-surface p-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="min-w-0">
          <FieldLabel htmlFor="pronunciation-inline-term">Từ</FieldLabel>
          <Input
            id="pronunciation-inline-term"
            value={term}
            onChange={(e) => handleTermChange(e.target.value)}
            placeholder="Ví dụ: CO₂, Python"
          />
        </div>
        <div className="min-w-0">
          <FieldLabel htmlFor="pronunciation-inline-reading">Đọc là</FieldLabel>
          <Input
            id="pronunciation-inline-reading"
            value={reading}
            onChange={(e) => handleReadingChange(e.target.value)}
            placeholder="Ví dụ: xê ô hai, pai thơn"
          />
        </div>
      </div>

      {validationError && <Alert variant="danger">{validationError}</Alert>}
      {serverError && <Alert variant="danger">{serverError}</Alert>}
      {savedMessage && <Alert variant="success">{savedMessage}</Alert>}

      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          loading={previewing}
          disabled={!playing && (!validation.canPreview || previewDisabled || saving || previewing)}
          onClick={() => (playing ? onStop() : void handlePreview())}
        >
          {playing ? "Dừng" : `Nghe thử${previewCost > 0 ? ` (${previewCost} credit)` : ""}`}
        </Button>
        <Button
          type="button"
          size="sm"
          loading={saving}
          disabled={!validation.canSave || saving || previewing}
          onClick={() => void handleSave()}
        >
          Lưu
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={onClose}>
          Đóng
        </Button>
        <a
          href="/pronunciations"
          target="_blank"
          rel="noreferrer"
          className="ml-auto text-xs text-fg-secondary underline-offset-2 hover:text-fg hover:underline"
        >
          Cách đọc của tôi
        </a>
      </div>
    </div>
  );
}
