"use client";

/** Chỗ phụ ở trang chủ để tạo, sửa và xóa gói môn học riêng. */
import React, { useState } from "react";
import type { SubjectPackInfo } from "@lecture/design-system";
import { deleteCustomPack } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useAction } from "@/lib/use-action";
import { Alert, Button, Card, CardContent } from "@/ui";
import { PackBuilderModal } from "./PackBuilderModal";
import { usePacks } from "./use-packs";

export function PackSection() {
  const { token, user } = useAuth();
  const { packs, setPacks } = usePacks();
  const [editing, setEditing] = useState<SubjectPackInfo | null>(null);
  const [open, setOpen] = useState(false);
  const { error, run } = useAction();

  const ownPacks = packs.filter((pack) => pack.source === "custom" && pack.is_owned);

  function openBuilder(pack: SubjectPackInfo | null) {
    setEditing(pack);
    setOpen(true);
  }

  function handleSaved(saved: SubjectPackInfo) {
    setPacks((prev) => [...prev.filter((pack) => pack.id !== saved.id), saved]);
  }

  const remove = (pack: SubjectPackInfo) => {
    if (!window.confirm(`Xóa gói môn học "${pack.name}"?`)) return;
    run(async () => {
      await deleteCustomPack(token, pack.id);
      setPacks((prev) => prev.filter((p) => p.id !== pack.id));
    });
  };

  return (
    <Card>
      <CardContent>
        <details className="space-y-3">
          <summary className="cursor-pointer text-sm font-medium">Gói môn học của tôi</summary>
          {error && <Alert variant="danger">{error}</Alert>}
          {ownPacks.map((pack) => (
            <div key={pack.id} className="flex items-center gap-2 text-sm">
              <span className="flex-1">{pack.name}</span>
              <Button type="button" variant="ghost" size="sm" onClick={() => openBuilder(pack)}>
                Sửa
              </Button>
              <Button type="button" variant="danger" size="sm" onClick={() => remove(pack)}>
                Xóa
              </Button>
            </div>
          ))}
          <Button type="button" variant="secondary" size="sm" onClick={() => openBuilder(null)}>
            Tạo gói môn học mới
          </Button>
        </details>
      </CardContent>
      <PackBuilderModal
        open={open}
        token={token}
        isAdmin={user?.role === "admin"}
        initialPack={editing}
        onClose={() => setOpen(false)}
        onSaved={handleSaved}
      />
    </Card>
  );
}
