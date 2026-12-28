/** Hàm thuần lọc danh sách bài giảng theo tên bài và tên môn (bỏ dấu tiếng Việt). */

export interface SubjectPackOption {
  id: string;
  name: string;
}

export interface SearchableLecture {
  title: string;
  subject_pack: string;
}

/** Lấy tên môn từ danh sách gói, không tìm thấy thì trả chuỗi rỗng. */
export function subjectName(packs: readonly SubjectPackOption[], packId: string): string {
  return packs.find((pack) => pack.id === packId)?.name ?? "";
}

function normalize(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[đĐ]/g, "d")
    .toLowerCase();
}

/** Giữ các bài có đủ mọi từ khóa trong tên bài hoặc tên môn, giữ nguyên thứ tự. */
export function searchLectures<T extends SearchableLecture>(
  lectures: readonly T[],
  query: string,
  nameOf: (packId: string) => string
): T[] {
  const words = normalize(query).trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) {
    return [...lectures];
  }
  return lectures.filter((lecture) => {
    const haystack = normalize(`${lecture.title} ${nameOf(lecture.subject_pack)}`);
    return words.every((word) => haystack.includes(word));
  });
}
