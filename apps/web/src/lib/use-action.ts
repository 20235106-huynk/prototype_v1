"use client";

import { useCallback, useState } from "react";
import { errorMessage } from "@/lib/api";

/** Chạy một lệnh gọi máy chủ: giữ trạng thái đang chờ và câu báo lỗi để hiện ra. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = useCallback(async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }, []);

  return { busy, error, run };
}
