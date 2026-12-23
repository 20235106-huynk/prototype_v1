import type { Lecture, Material } from "@lecture/design-system";
import { listMaterials } from "@/lib/api";

/** Tài liệu của bài. null: bài chưa có tài liệu, hoặc có nhưng không còn trong danh sách gần đây. */
export async function findMaterial(
  token: string,
  materialId: Lecture["material_id"]
): Promise<Material | null> {
  if (!materialId) return null;
  // TODO(PR-PIPE-02): Dùng getMaterial. Danh sách chỉ có 50 tài liệu mới nhất nên có thể thiếu.
  const materials = await listMaterials(token);
  return materials.find((item) => item.id === materialId) ?? null;
}
