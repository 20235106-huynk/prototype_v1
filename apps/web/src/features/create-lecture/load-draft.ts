import type { Lecture } from "@lecture/design-system";
import { getLecture, listMaterials } from "@/lib/api";
import { formFromLecture, type DraftForm } from "./draft-form";

/** Bài còn ở bước Chuẩn bị: chưa có dàn ý và AI không đang làm. */
export function isPreparing(lecture: Lecture): boolean {
  return lecture.status === "draft" && !lecture.active_run;
}

/** Tải bài nháp và tài liệu của nó. form = null: bài đã qua bước Chuẩn bị. */
export async function loadDraft(
  token: string,
  id: string
): Promise<{ lecture: Lecture; form: DraftForm | null }> {
  const lecture = await getLecture(token, id);
  if (!isPreparing(lecture)) return { lecture, form: null };
  // TODO(PR-PIPE-02): Dùng getMaterial. Danh sách chỉ có 50 tài liệu mới nhất nên có thể thiếu.
  const materials = lecture.material_id ? await listMaterials(token) : [];
  const material = materials.find((item) => item.id === lecture.material_id) ?? null;
  return { lecture, form: formFromLecture(lecture, material) };
}
