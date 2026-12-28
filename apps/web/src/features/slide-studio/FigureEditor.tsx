"use client";

/** Sửa thông số của hình khoa học rồi vẽ lại (0 credit). */
import React, { useEffect, useMemo, useRef, useState } from "react";
import { FIGURE_KIND_LABELS, type Figure } from "@lecture/design-system";
import { ApiError, errorMessage } from "@/lib/api";
import { Button } from "@/ui";
import { FigureFields, knownFieldPaths } from "./figure-fields";
import { readForm, sameFigure, serverErrors, toForm, type FigureForm } from "./figure-form";
import { createRedrawQueue, type RedrawQueue } from "./redraw-queue";

type DrawStatus = "idle" | "drawing" | "done" | "error";

export function FigureEditor({
  figure,
  onSave,
}: {
  figure: Figure;
  onSave: (figure: Figure) => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState<FigureForm>(() => toForm(figure));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [status, setStatus] = useState<DrawStatus>("idle");

  const formRef = useRef(form);
  formRef.current = form;

  const onSaveRef = useRef(onSave);
  onSaveRef.current = onSave;

  const editGenRef = useRef(0);
  const inFlightCountRef = useRef(0);
  const sentFiguresRef = useRef<Figure[]>([]);
  const prevPropFigureRef = useRef<Figure>(figure);

  const queueRef = useRef<RedrawQueue<Figure> | null>(null);
  if (!queueRef.current) {
    queueRef.current = createRedrawQueue<Figure>(async (nextFigure) => {
      const myGen = editGenRef.current;
      inFlightCountRef.current += 1;
      sentFiguresRef.current.push(nextFigure);
      setStatus("drawing");
      try {
        await onSaveRef.current(nextFigure);
        if (editGenRef.current === myGen && !queueRef.current?.hasPending()) {
          setErrors({});
          setStatus("done");
        }
      } catch (err) {
        const sentIdx = sentFiguresRef.current.indexOf(nextFigure);
        if (sentIdx !== -1) sentFiguresRef.current.splice(sentIdx, 1);
        // Bỏ qua lỗi của lượt cũ nếu giáo viên đã sửa tiếp và có bản mới hơn đang chờ.
        if (queueRef.current?.hasPending() || editGenRef.current !== myGen) {
          return;
        }
        setStatus("error");
        if (err instanceof ApiError && err.status === 422 && err.fieldErrors) {
          setErrors(serverErrors(formRef.current, err.fieldErrors));
        } else {
          setErrors({ "": errorMessage(err) });
        }
      } finally {
        inFlightCountRef.current -= 1;
      }
    }, 1000);
  }

  // Đổi slide hoặc gỡ component khi còn lượt đang chờ thì vẽ ngay, không bỏ.
  useEffect(() => {
    const queue = queueRef.current;
    return () => {
      queue?.flush();
    };
  }, []);

  // Đồng bộ khi figure từ máy chủ thay đổi (phân biệt bản mình vừa gửi với nơi khác sửa).
  useEffect(() => {
    if (sameFigure(figure, prevPropFigureRef.current)) return;
    prevPropFigureRef.current = figure;

    const sentIdx = sentFiguresRef.current.findIndex((f) => sameFigure(f, figure));
    if (sentIdx !== -1) {
      sentFiguresRef.current.splice(0, sentIdx + 1);
      if (!queueRef.current?.hasPending() && inFlightCountRef.current === 0) {
        const current = readForm(formRef.current);
        if (current.figure && !sameFigure(current.figure, figure)) {
          setForm(toForm(figure));
          setErrors({});
          setStatus("idle");
        }
      }
      return;
    }

    sentFiguresRef.current = [];
    queueRef.current?.cancel();
    editGenRef.current += 1;
    setForm(toForm(figure));
    setErrors({});
    setStatus("idle");
  }, [figure]);

  const unmatchedErrors = useMemo(() => {
    const known = knownFieldPaths(form);
    return Object.entries(errors).filter(([path]) => !known.has(path));
  }, [form, errors]);

  function handleChange(nextForm: FigureForm) {
    editGenRef.current += 1;
    setForm(nextForm);
    const result = readForm(nextForm);
    if (!result.figure) {
      queueRef.current?.cancel();
      setErrors(result.errors);
      setStatus("idle");
      return;
    }
    setErrors({});
    if (inFlightCountRef.current === 0) {
      setStatus("idle");
    }
    queueRef.current?.push(result.figure);
  }

  function handleRetry() {
    const result = readForm(form);
    if (!result.figure) {
      setErrors(result.errors);
      return;
    }
    setErrors({});
    queueRef.current?.push(result.figure);
    queueRef.current?.flush();
  }

  function handleClose() {
    queueRef.current?.flush();
    setOpen(false);
  }

  if (!open) {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="secondary" size="sm" onClick={() => setOpen(true)}>
          Sửa hình
        </Button>
        {status === "error" && (
          <span className="text-xs text-danger">Chưa vẽ lại được. Mở ra để xem lỗi.</span>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-3 rounded-xl border border-border bg-canvas p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-medium">{FIGURE_KIND_LABELS[figure.kind]}</p>
        <div className="flex items-center gap-2">
          {status === "drawing" && <span className="text-xs text-fg-muted">Đang vẽ lại…</span>}
          {status === "done" && <span className="text-xs text-fg-muted">Đã vẽ lại</span>}
          {status === "error" && (
            <Button type="button" variant="secondary" size="sm" onClick={handleRetry}>
              Vẽ lại
            </Button>
          )}
          <Button type="button" variant="ghost" size="sm" onClick={handleClose}>
            Đóng
          </Button>
        </div>
      </div>

      <FigureFields form={form} errors={errors} onChange={handleChange} />

      {unmatchedErrors.length > 0 && (
        <div className="space-y-1">
          {unmatchedErrors.map(([path, msg]) => (
            <p key={path || "__root__"} className="text-xs text-danger">
              {msg}
            </p>
          ))}
        </div>
      )}

      <p className="text-xs text-fg-muted">
        Vẽ lại miễn phí và được lưu ngay. Lời đọc của slide này sẽ cần xem lại.
      </p>
    </div>
  );
}
