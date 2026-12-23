"use client";

import { useRef, useState } from "react";
import type { Material } from "@lecture/design-system";
import { errorMessage, uploadMaterial } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/** Tải tài liệu lên. Chọn file khác khi file trước chưa xong thì chỉ nhận file chọn sau cùng. */
export function useMaterialUpload(onUploaded: (material: Material) => void) {
  const { token } = useAuth();
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const lastUpload = useRef(0);

  const upload = async (files: File[]) => {
    const id = ++lastUpload.current;
    const isLatest = () => id === lastUpload.current;
    setUploading(true);
    setError("");
    try {
      const material = await uploadMaterial(token, files);
      if (isLatest()) onUploaded(material);
    } catch (err) {
      if (isLatest()) setError(errorMessage(err));
    } finally {
      if (isLatest()) setUploading(false);
    }
  };

  return { upload, uploading, error };
}
