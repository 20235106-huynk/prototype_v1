"use client";

/** Danh sách tài liệu đã tải lên, để soạn thêm bài mà không phải tải lại file. */
import React, { useEffect, useId, useState } from "react";
import type { Material } from "@lecture/design-system";
import { errorMessage, listMaterials } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Button } from "@/ui";
import { describeMaterial } from "./describe-material";

/** Phải giống giới hạn của GET /materials (apps/api/app/domains/materials/router.py). */
const LIST_LIMIT = 50;

export function MaterialPicker({
  selectedId,
  onChoose,
}: {
  selectedId: string | undefined;
  onChoose: (material: Material) => void;
}) {
  const { token } = useAuth();
  const name = useId();
  /** null: đang tải. */
  const [materials, setMaterials] = useState<Material[] | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    setMaterials(null);
    setError("");
    listMaterials(token)
      .then((list) => {
        if (active) setMaterials(list);
      })
      .catch((err) => {
        if (active) setError(errorMessage(err));
      });
    return () => {
      active = false;
    };
  }, [token, attempt]);

  if (error) {
    return (
      <Alert variant="danger" title="Chưa tải được danh sách tài liệu">
        <p className="text-sm">{error}</p>
        <Button
          type="button"
          variant="secondary"
          className="mt-2"
          onClick={() => setAttempt((count) => count + 1)}
        >
          Thử lại
        </Button>
      </Alert>
    );
  }
  if (materials === null) {
    return (
      <p role="status" className="text-sm text-fg-secondary">
        Đang tải danh sách tài liệu...
      </p>
    );
  }
  if (materials.length === 0) {
    return (
      <p role="status" className="text-sm text-fg-secondary">
        Bạn chưa có tài liệu nào. Hãy chọn &quot;Tải file mới&quot; ở trên.
      </p>
    );
  }

  return (
    <fieldset className="space-y-2">
      <legend className="sr-only">Tài liệu đã tải lên</legend>
      {materials.length >= LIST_LIMIT && (
        <p className="text-sm text-fg-secondary">
          Danh sách chỉ hiện {LIST_LIMIT} tài liệu mới nhất. Không thấy tài liệu cần dùng thì bạn
          tải lại file.
        </p>
      )}
      <div className="max-h-80 space-y-2 overflow-y-auto p-1">
        {materials.map((item) => (
          <label
            key={item.id}
            className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 ${
              item.id === selectedId ? "border-brand bg-brand-subtle" : "border-border bg-surface"
            }`}
          >
            <input
              type="radio"
              name={name}
              checked={item.id === selectedId}
              onChange={() => onChoose(item)}
              onKeyDown={(e) => e.key === "Enter" && e.preventDefault()}
              className="mt-1 h-5 w-5 shrink-0 accent-[var(--ds-brand)]"
            />
            <span className="min-w-0">
              <span className="block break-words text-base font-medium text-fg">
                {item.filename}
              </span>
              <span className="block text-sm text-fg-secondary">{describeMaterial(item)}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
