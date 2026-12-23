/** Lưu thông tin tiết dạy mà không để máy chủ đổi khoảng trang ngầm hay mất chữ vì mất chương trình. */
import type { CreateLecturePayload, Lecture } from "@lecture/design-system";
import { ApiError, createLecture, updateLecture } from "@/lib/api";

/**
 * Gắn bài hay tài liệu mới mà không gửi khoảng trang thì máy chủ tự điền trang nguồn của bài.
 * Giáo viên không biết việc đó, nên gửi kèm khoảng trang đang lưu; tài liệu mới thì để trống.
 */
export function pagesToKeep(
  lecture: Lecture | null,
  payload: CreateLecturePayload
): Pick<CreateLecturePayload, "source_page_start" | "source_page_end"> {
  const materialId = payload.material_id ?? lecture?.material_id;
  // Bài chưa có tài liệu thì máy chủ không điền trang, và từ chối nếu gửi.
  if (!payload.curriculum_item_id || !materialId) return {};
  if (payload.source_page_start !== undefined) return {};
  if (!lecture || materialId !== lecture.material_id) {
    return { source_page_start: null, source_page_end: null };
  }
  if (payload.curriculum_item_id === lecture.curriculum_item_id) return {};
  const { source_page_start, source_page_end } = lecture;
  return { source_page_start, source_page_end };
}

export interface SavedLesson {
  lecture: Lecture;
  /** Bài trong chương trình không gắn được nữa; các thông tin khác vẫn đã lưu. */
  lostItemId: string | null;
}

/** `lecture` là bản đang có trên máy chủ; null thì tạo bài mới. */
export async function saveLesson(
  token: string,
  lecture: Lecture | null,
  payload: CreateLecturePayload
): Promise<SavedLesson> {
  const send = (body: CreateLecturePayload) => {
    const full = { ...body, ...pagesToKeep(lecture, body) };
    return lecture
      ? updateLecture(token, lecture.id, { ...full, content_version: lecture.content_version })
      : createLecture(token, full);
  };

  const itemId = payload.curriculum_item_id;
  try {
    return { lecture: await send(payload), lostItemId: null };
  } catch (err) {
    // 404: chương trình đã bị xóa hoặc thôi chia sẻ. 422: đã bị bỏ duyệt. Lỗi do chuyện khác thì
    // lần gửi không kèm bài này cũng lỗi y như vậy.
    const maybeLost = err instanceof ApiError && (err.status === 404 || err.status === 422);
    if (!itemId || !maybeLost) throw err;
    return { lecture: await send({ ...payload, curriculum_item_id: null }), lostItemId: itemId };
  }
}
