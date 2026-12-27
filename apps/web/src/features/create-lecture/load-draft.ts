import type { Lecture } from "@lecture/design-system";
import { getLecture } from "@/lib/api";
import { formFromLecture, type DraftForm } from "./draft-form";
import { findMaterial } from "./find-material";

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
  const material = await findMaterial(token, lecture.material_id);
  return { lecture, form: formFromLecture(lecture, material) };
}
