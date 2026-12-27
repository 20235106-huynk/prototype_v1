import type { Lecture, Material } from "@lecture/design-system";
import { ApiError, getMaterial } from "@/lib/api";

/** Tài liệu của bài. null: bài chưa có tài liệu, hoặc tài liệu không còn trên máy chủ. */
export async function findMaterial(
  token: string,
  materialId: Lecture["material_id"]
): Promise<Material | null> {
  if (!materialId) return null;
  try {
    return await getMaterial(token, materialId);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) return null;
    throw err;
  }
}
