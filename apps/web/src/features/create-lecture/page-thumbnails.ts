"use client";

/** Tải ảnh thu nhỏ của các trang PDF theo từng nhóm, chỉ khi trang sắp hiện ra. */
import { useCallback, useEffect, useRef, useState } from "react";
import { getPageThumbnails } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/** Phải giống THUMBNAIL_BATCH ở apps/api/app/domains/materials/router.py. */
const THUMBNAIL_BATCH = 12;

export function usePageThumbnails(materialId: string, enabled: boolean) {
  const { token } = useAuth();
  const [images, setImages] = useState<Record<number, string | null>>({});
  const waiting = useRef<number[]>([]);
  const asked = useRef(new Set<number>());
  const session = useRef<{ active: boolean; busy: boolean }>({ active: false, busy: false });

  useEffect(() => {
    const current = { active: true, busy: false };
    session.current = current;
    waiting.current = [];
    asked.current = new Set();
    setImages({});
    return () => {
      current.active = false;
    };
  }, [materialId, token]);

  /** Gọi khi trang sắp vào khung nhìn. Mỗi lúc chỉ tải một nhóm, nhóm vừa cuộn tới đi trước. */
  const request = useCallback(
    (page: number) => {
      const start = page - ((page - 1) % THUMBNAIL_BATCH);
      if (!enabled || asked.current.has(start)) return;
      asked.current.add(start);
      waiting.current.push(start);

      const current = session.current;
      if (current.busy) return;
      current.busy = true;
      void (async () => {
        while (current.active && waiting.current.length > 0) {
          const next = waiting.current.pop()!;
          try {
            const batch = await getPageThumbnails(token, materialId, next);
            if (!current.active) return;
            setImages((old) => ({
              ...old,
              ...Object.fromEntries(batch.map((item) => [item.page, item.image])),
            }));
          } catch {
            // Thiếu ảnh thu nhỏ thì ô vẫn có số trang; cuộn lại tới đó sẽ tải lại.
            if (current.active) asked.current.delete(next);
          }
        }
        current.busy = false;
      })();
    },
    [enabled, materialId, token]
  );

  return { images, request };
}
