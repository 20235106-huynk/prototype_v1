"use client";

/** Hộp thoại tìm và chọn hình có sẵn trong kho của môn, hoặc nhờ AI vẽ mới (PR-LIB-06). */
import React, { useEffect, useMemo, useRef, useState } from "react";
import type { ElementKind, LibraryElement, SlideSpec } from "@lecture/design-system";
import { errorMessage, listElements } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  FieldLabel,
  Input,
  Select,
  Textarea,
} from "@/ui";
import { elementQuery, mergePage, subjectChoices } from "./element-library";
import { shownHint } from "./image-requests";

const CHECKERBOARD_STYLE: React.CSSProperties = {
  backgroundImage:
    "conic-gradient(var(--ds-surface-muted) 90deg, var(--ds-surface-inset) 90deg 180deg, var(--ds-surface-muted) 180deg 270deg, var(--ds-surface-inset) 270deg)",
  backgroundSize: "16px 16px",
};

const KIND_OPTIONS: { value: ElementKind | ""; label: string }[] = [
  { value: "", label: "Tất cả" },
  { value: "sticker", label: "Sticker tách nền" },
  { value: "character", label: "Nhân vật" },
  { value: "scene", label: "Cảnh minh họa" },
];

export interface ElementLibraryModalProps {
  open: boolean;
  slide: SlideSpec;
  currentSubjectPack: string;
  packs: readonly { id: string; name: string }[];
  aiImages?: boolean;
  aiDisabled: boolean;
  costPerImage: number | null;
  onSelect: (elementId: string) => Promise<void>;
  onCreateAi: (imagePrompt: string | null, kind: "scene" | "sticker") => Promise<void>;
  onClose: () => void;
}

export function ElementLibraryModal(props: ElementLibraryModalProps) {
  if (!props.open) return null;
  return <ElementLibraryDialog {...props} />;
}

function ElementLibraryDialog({
  slide,
  currentSubjectPack,
  packs,
  aiImages = true,
  aiDisabled,
  costPerImage,
  onSelect,
  onCreateAi,
  onClose,
}: ElementLibraryModalProps) {
  const { token } = useAuth();
  const searchInputRef = useRef<HTMLInputElement>(null);
  const requestIdRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const [searchInput, setSearchInput] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [subjectPack, setSubjectPack] = useState(currentSubjectPack);
  const [kind, setKind] = useState<ElementKind | "">("");
  const [items, setItems] = useState<LibraryElement[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const [reloadTick, setReloadTick] = useState(0);
  const [pickingId, setPickingId] = useState<string | null>(null);

  const [prompt, setPrompt] = useState(() => shownHint(slide));
  const [aiKind, setAiKind] = useState<"scene" | "sticker">("scene");
  const [submittingAi, setSubmittingAi] = useState(false);

  const subjects = useMemo(
    () => subjectChoices(packs, currentSubjectPack),
    [packs, currentSubjectPack]
  );

  // Mở hộp thoại thì đưa con trỏ vào ô tìm hình; đóng thì trả về nút đã mở.
  useEffect(() => {
    const previous =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    searchInputRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCloseRef.current();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      if (previous && previous.isConnected) previous.focus();
    };
  }, []);

  // Chờ 300 ms sau khi ngừng gõ mới gọi máy chủ tìm.
  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQuery(searchInput), 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  // Tải trang đầu khi bộ lọc đổi; hủy và bỏ qua kết quả trả về trễ của lần tìm trước.
  useEffect(() => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = ++requestIdRef.current;

    setLoading(true);
    setLoadingMore(false);
    setError("");

    const query = elementQuery({
      subjectPack,
      kind,
      q: debouncedQuery,
      offset: 0,
    });

    listElements(token, query, controller.signal)
      .then((page) => {
        if (reqId !== requestIdRef.current) return;
        setItems(page.items);
        setTotal(page.total);
        setLoading(false);
      })
      .catch((err) => {
        if (reqId !== requestIdRef.current || controller.signal.aborted) return;
        setError(errorMessage(err));
        setLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, [token, subjectPack, kind, debouncedQuery, reloadTick]);

  async function handleLoadMore() {
    if (loading || loadingMore || items.length >= total) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const reqId = ++requestIdRef.current;

    setLoadingMore(true);
    setError("");

    const query = elementQuery({
      subjectPack,
      kind,
      q: debouncedQuery,
      offset: items.length,
    });

    try {
      const page = await listElements(token, query, controller.signal);
      if (reqId !== requestIdRef.current) return;
      setItems((prev) => mergePage(prev, page.items));
      setTotal(page.total);
    } catch (err) {
      if (reqId !== requestIdRef.current || controller.signal.aborted) return;
      setError(errorMessage(err));
    } finally {
      if (reqId === requestIdRef.current) setLoadingMore(false);
    }
  }

  function handleRetry() {
    if (items.length > 0 && items.length < total) {
      void handleLoadMore();
    } else {
      setReloadTick((n) => n + 1);
    }
  }

  async function handleSelect(elementId: string) {
    if (pickingId !== null) return;
    setPickingId(elementId);
    try {
      await onSelect(elementId);
    } finally {
      setPickingId(null);
    }
  }

  async function handleCreateAi() {
    if (aiDisabled || submittingAi) return;
    setSubmittingAi(true);
    try {
      const trimmed = prompt.trim();
      // Chưa sửa gợi ý thì để máy chủ dùng lời nhắc AI đã viết riêng cho slide.
      const unchanged = trimmed === "" || trimmed === shownHint(slide).trim();
      await onCreateAi(unchanged ? null : trimmed, aiKind);
    } finally {
      setSubmittingAi(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="element-library-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-3 backdrop-blur-xs sm:p-4"
    >
      <Card className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden shadow-floating">
        <CardHeader className="shrink-0">
          <div className="min-w-0 space-y-1">
            <CardTitle id="element-library-title">Thư viện hình của môn</CardTitle>
            <CardDescription>
              Chọn hình có sẵn để gắn vào slide ngay, miễn phí (0 credit).
            </CardDescription>
          </div>
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Đóng
          </Button>
        </CardHeader>

        <CardContent className="flex-1 space-y-4 overflow-y-auto">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
            <div className="min-w-0 sm:col-span-5">
              <FieldLabel htmlFor="element-library-search">Tìm hình</FieldLabel>
              <Input
                ref={searchInputRef}
                id="element-library-search"
                type="search"
                placeholder="Nhập từ khóa..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>
            <div className="min-w-0 sm:col-span-4">
              <FieldLabel htmlFor="element-library-subject">Môn học</FieldLabel>
              <Select
                id="element-library-subject"
                value={subjectPack}
                onChange={(e) => setSubjectPack(e.target.value)}
              >
                {subjects.map((choice) => (
                  <option key={choice.value} value={choice.value}>
                    {choice.label}
                  </option>
                ))}
              </Select>
            </div>
            <div className="min-w-0 sm:col-span-3">
              <FieldLabel htmlFor="element-library-kind">Loại hình</FieldLabel>
              <Select
                id="element-library-kind"
                value={kind}
                onChange={(e) => setKind(e.target.value as ElementKind | "")}
              >
                {KIND_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {error && (
            <div className="space-y-2">
              <Alert variant="danger">{error}</Alert>
              <Button type="button" variant="secondary" size="sm" onClick={handleRetry}>
                Thử lại
              </Button>
            </div>
          )}

          {loading && items.length === 0 ? (
            <p className="py-8 text-center text-sm text-fg-muted">Đang tải thư viện hình...</p>
          ) : !loading && !error && items.length === 0 ? (
            <p className="py-8 text-center text-sm text-fg-muted">Chưa có hình phù hợp</p>
          ) : (
            items.length > 0 && (
              <div className="space-y-3">
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
                  {items.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      aria-label={`Dùng hình ${item.title}`}
                      disabled={pickingId !== null}
                      onClick={() => void handleSelect(item.id)}
                      className="group flex min-w-0 cursor-pointer flex-col gap-2 rounded-xl border border-border bg-surface p-2 text-left transition-colors hover:border-brand-text focus-visible:border-brand-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-text/40 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      <div
                        style={CHECKERBOARD_STYLE}
                        className="flex aspect-[4/3] w-full items-center justify-center overflow-hidden rounded-lg border border-border"
                      >
                        <img
                          src={item.image_url}
                          alt={item.title}
                          loading="lazy"
                          className="h-full w-full object-contain p-1.5"
                        />
                      </div>
                      <div className="min-w-0 space-y-1">
                        <p className="line-clamp-2 break-words text-xs font-medium text-fg">
                          {item.title}
                        </p>
                        <div className="flex flex-wrap items-center gap-1.5">
                          {item.status === "verified" && (
                            <Badge variant="success">✓ Đã duyệt</Badge>
                          )}
                          <span className="text-[11px] text-fg-muted">Miễn phí (0 credit)</span>
                        </div>
                      </div>
                    </button>
                  ))}
                </div>

                {items.length < total && (
                  <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
                    <span className="text-xs text-fg-muted">
                      Đang hiện {items.length}/{total} hình
                    </span>
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      loading={loadingMore}
                      disabled={loading || loadingMore}
                      onClick={() => void handleLoadMore()}
                    >
                      Xem thêm
                    </Button>
                  </div>
                )}
              </div>
            )
          )}

          {aiImages && (
            <div className="space-y-3 rounded-xl border border-border bg-canvas-subtle p-3.5">
              <p className="text-sm font-medium text-fg">Chưa thấy hình cần tìm?</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
                <div className="min-w-0 sm:col-span-8">
                  <FieldLabel htmlFor="element-library-prompt">Mô tả hình</FieldLabel>
                  <Textarea
                    id="element-library-prompt"
                    rows={2}
                    maxLength={1000}
                    placeholder="Để trống thì AI vẽ theo tên slide."
                    disabled={aiDisabled || submittingAi}
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                  />
                </div>
                <div className="min-w-0 sm:col-span-4">
                  <FieldLabel htmlFor="element-library-ai-kind">Kiểu hình</FieldLabel>
                  <Select
                    id="element-library-ai-kind"
                    disabled={aiDisabled || submittingAi}
                    value={aiKind}
                    onChange={(e) => setAiKind(e.target.value as "scene" | "sticker")}
                  >
                    <option value="scene">Ảnh minh họa đầy đủ</option>
                    <option value="sticker">Sticker tách nền</option>
                  </Select>
                </div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs text-fg-muted">
                  Hình tạo bằng AI sẽ vào kho chung của môn, bạn đừng ghi thông tin riêng tư vào mô
                  tả.
                </p>
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  loading={submittingAi}
                  disabled={aiDisabled || submittingAi}
                  onClick={() => void handleCreateAi()}
                >
                  Tạo bằng AI{costPerImage !== null && ` (${costPerImage} credit)`}
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
