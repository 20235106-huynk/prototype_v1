"use client";

/** Hỏi lại máy chủ trong lúc tài liệu đang được đọc nền; rời màn hình thì dừng hỏi. */
import { useEffect, useRef, useState } from "react";
import type { Material } from "@lecture/design-system";
import { ApiError, errorMessage, getMaterial } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const POLL_DELAY_MS = 2000;

/** Trả câu báo lỗi của lần hỏi gần nhất. */
export function useMaterialPolling(material: Material, onUpdate: (material: Material) => void) {
  const { token } = useAuth();
  const [problem, setProblem] = useState("");
  const update = useRef(onUpdate);
  update.current = onUpdate;
  const { id } = material;
  const processing = material.indexing_status === "processing";

  useEffect(() => {
    setProblem("");
    if (!processing) return;
    let active = true;
    let timer = setTimeout(ask, POLL_DELAY_MS);

    async function ask() {
      try {
        const latest = await getMaterial(token, id);
        if (!active) return;
        setProblem("");
        update.current(latest);
        if (latest.indexing_status !== "processing") return;
      } catch (err) {
        if (!active) return;
        setProblem(errorMessage(err));
        // Đã bị xóa ở nơi khác thì hỏi nữa cũng vậy.
        if (err instanceof ApiError && err.status === 404) return;
      }
      timer = setTimeout(ask, POLL_DELAY_MS);
    }

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [token, id, processing]);

  return problem;
}
