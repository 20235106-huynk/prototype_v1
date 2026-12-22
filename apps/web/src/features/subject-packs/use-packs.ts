"use client";

import { useEffect, useState } from "react";
import type { SubjectPackInfo } from "@lecture/design-system";
import { listSubjectPacks } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/** Gói môn học dùng được: có sẵn, công khai và của riêng giáo viên. */
export function usePacks() {
  const { token } = useAuth();
  const [packs, setPacks] = useState<SubjectPackInfo[]>([]);

  useEffect(() => {
    listSubjectPacks(token).then(setPacks).catch(() => {});
  }, [token]);

  return { packs, setPacks };
}
