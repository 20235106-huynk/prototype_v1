"use client";

/** Trang quản lý danh sách cách đọc riêng dùng chung cho mọi bài giảng của giáo viên. */
import React, { useCallback, useEffect, useMemo, useState } from "react";
import type { Pronunciation } from "@lecture/design-system";
import {
  createPronunciation,
  deletePronunciation,
  errorMessage,
  listPronunciations,
  updatePronunciation,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, FieldLabel, Input } from "@/ui";
import { NORMAL_READING_LABEL, validatePronunciationInput } from "./pronunciation-helpers";

export function PronunciationsScreen(): React.JSX.Element {
  const { token } = useAuth();
  const [entries, setEntries] = useState<Pronunciation[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  // Biểu mẫu thêm mục mới.
  const [newTerm, setNewTerm] = useState("");
  const [newReading, setNewReading] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");

  // Chỉnh sửa tại chỗ cho một dòng.
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTerm, setEditTerm] = useState("");
  const [editReading, setEditReading] = useState("");
  const [editSaving, setEditSaving] = useState(false);
  const [editError, setEditError] = useState("");

  // Xác nhận xóa tại chỗ (không dùng window.confirm).
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const data = await listPronunciations(token);
      setEntries(data);
    } catch (err) {
      setLoadError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  const createValidation = useMemo(
    () => validatePronunciationInput(newTerm, newReading, { requireReading: false }),
    [newTerm, newReading]
  );

  const editValidation = useMemo(
    () => validatePronunciationInput(editTerm, editReading, { requireReading: false }),
    [editTerm, editReading]
  );

  const handleCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!createValidation.canSave || creating) return;
    setCreating(true);
    setCreateError("");
    try {
      const created = await createPronunciation(token, {
        term: createValidation.term,
        reading: createValidation.reading,
      });
      setEntries((prev) => [created, ...prev]);
      setNewTerm("");
      setNewReading("");
    } catch (err) {
      setCreateError(errorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const startEdit = (entry: Pronunciation) => {
    setDeletingId(null);
    setDeleteError("");
    setEditingId(entry.id);
    setEditTerm(entry.term);
    setEditReading(entry.reading ?? "");
    setEditError("");
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditTerm("");
    setEditReading("");
    setEditError("");
  };

  const handleSaveEdit = async (id: string) => {
    if (!editValidation.canSave || editSaving) return;
    setEditSaving(true);
    setEditError("");
    try {
      const updated = await updatePronunciation(token, id, {
        term: editValidation.term,
        reading: editValidation.reading,
      });
      setEntries((prev) => prev.map((item) => (item.id === id ? updated : item)));
      cancelEdit();
    } catch (err) {
      setEditError(errorMessage(err));
    } finally {
      setEditSaving(false);
    }
  };

  const startDelete = (id: string) => {
    setEditingId(null);
    setEditError("");
    setDeletingId(id);
    setDeleteError("");
  };

  const cancelDelete = () => {
    setDeletingId(null);
    setDeleteError("");
  };

  const handleConfirmDelete = async (id: string) => {
    setDeleteBusy(true);
    setDeleteError("");
    try {
      await deletePronunciation(token, id);
      setEntries((prev) => prev.filter((item) => item.id !== id));
      setDeletingId(null);
    } catch (err) {
      setDeleteError(errorMessage(err));
    } finally {
      setDeleteBusy(false);
    }
  };

  const createValidationError = createValidation.termError ?? createValidation.readingError;
  const editValidationError = editValidation.termError ?? editValidation.readingError;

  return (
    <div className="min-w-0 space-y-5">
      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Cách đọc của tôi</CardTitle>
        </CardHeader>
        <CardContent className="min-w-0 space-y-5">
          <form
            onSubmit={(event) => void handleCreate(event)}
            className="space-y-3 rounded-xl border border-border bg-surface-elevated p-4"
          >
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_auto] sm:items-end">
              <div className="min-w-0">
                <FieldLabel htmlFor="new-pronunciation-term">Từ</FieldLabel>
                <Input
                  id="new-pronunciation-term"
                  value={newTerm}
                  onChange={(e) => {
                    setNewTerm(e.target.value);
                    setCreateError("");
                  }}
                  placeholder="Ví dụ: CO₂, Python"
                />
              </div>
              <div className="min-w-0">
                <FieldLabel htmlFor="new-pronunciation-reading">Đọc là</FieldLabel>
                <Input
                  id="new-pronunciation-reading"
                  value={newReading}
                  onChange={(e) => {
                    setNewReading(e.target.value);
                    setCreateError("");
                  }}
                  placeholder="Để trống để đọc như bình thường"
                />
              </div>
              <Button
                type="submit"
                loading={creating}
                disabled={!createValidation.canSave || creating}
                className="w-full sm:w-auto"
              >
                Thêm
              </Button>
            </div>
            {createValidationError && <Alert variant="danger">{createValidationError}</Alert>}
            {createError && <Alert variant="danger">{createError}</Alert>}
          </form>

          {loadError && (
            <Alert variant="danger">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>{loadError}</span>
                <Button type="button" size="sm" variant="secondary" onClick={() => void load()}>
                  Thử lại
                </Button>
              </div>
            </Alert>
          )}

          {loading ? (
            <p className="text-sm text-fg-muted">Đang tải danh sách cách đọc...</p>
          ) : entries.length === 0 && !loadError ? (
            <p className="text-sm text-fg-muted">
              Chưa có mục cách đọc nào. Thêm những từ máy đọc chưa đúng để áp dụng cho mọi bài
              giảng của bạn.
            </p>
          ) : (
            <div className="min-w-0 divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface">
              <div className="hidden grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_8.5rem] gap-3 bg-surface-elevated px-4 py-2.5 text-xs font-medium text-fg-muted sm:grid">
                <div>Từ</div>
                <div>Đọc là</div>
                <div className="text-right">Thao tác</div>
              </div>

              {entries.map((entry) => {
                const isEditing = editingId === entry.id;
                const isDeleting = deletingId === entry.id;

                return (
                  <div
                    key={entry.id}
                    data-pronunciation-row="true"
                    className="min-w-0 space-y-2.5 px-4 py-3"
                  >
                    {isEditing ? (
                      <div className="space-y-2.5">
                        <div className="grid gap-2.5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_8.5rem] sm:items-center sm:gap-3">
                          <Input
                            aria-label="Sửa từ"
                            value={editTerm}
                            onChange={(e) => {
                              setEditTerm(e.target.value);
                              setEditError("");
                            }}
                          />
                          <Input
                            aria-label="Sửa cách đọc"
                            value={editReading}
                            onChange={(e) => {
                              setEditReading(e.target.value);
                              setEditError("");
                            }}
                            placeholder="Để trống để đọc như bình thường"
                          />
                          <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                            <Button
                              type="button"
                              size="sm"
                              loading={editSaving}
                              disabled={!editValidation.canSave || editSaving}
                              onClick={() => void handleSaveEdit(entry.id)}
                            >
                              Lưu
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              disabled={editSaving}
                              onClick={cancelEdit}
                            >
                              Hủy
                            </Button>
                          </div>
                        </div>
                        {editValidationError && (
                          <Alert variant="danger">{editValidationError}</Alert>
                        )}
                        {editError && <Alert variant="danger">{editError}</Alert>}
                      </div>
                    ) : (
                      <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_8.5rem] sm:items-center sm:gap-3">
                        <div className="min-w-0 break-words text-sm font-medium text-fg">
                          {entry.term}
                        </div>
                        <div className="min-w-0 break-words text-sm text-fg-secondary">
                          {entry.reading === null ? (
                            <span className="italic text-fg-muted">{NORMAL_READING_LABEL}</span>
                          ) : (
                            entry.reading
                          )}
                        </div>
                        <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => startEdit(entry)}
                          >
                            Sửa
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => startDelete(entry.id)}
                          >
                            Xóa
                          </Button>
                        </div>
                      </div>
                    )}

                    {isDeleting && (
                      <div className="space-y-2 rounded-lg border border-border bg-surface-elevated p-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-medium text-fg">Xóa mục này?</span>
                          <div className="flex flex-wrap items-center gap-2">
                            <Button
                              type="button"
                              size="sm"
                              variant="danger"
                              loading={deleteBusy}
                              disabled={deleteBusy}
                              onClick={() => void handleConfirmDelete(entry.id)}
                            >
                              Xác nhận xóa
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              disabled={deleteBusy}
                              onClick={cancelDelete}
                            >
                              Thôi
                            </Button>
                          </div>
                        </div>
                        {deleteError && <Alert variant="danger">{deleteError}</Alert>}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
