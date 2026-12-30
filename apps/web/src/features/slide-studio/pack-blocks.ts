/**
 * Lọc danh sách khối của gói môn cần hiện trong hộp thoại Thêm khối:
 * chỉ hiện khối thuộc môn đang dạy hoặc khối môn này có ưu tiên gợi ý.
 */
export function packBlocksFor(
  installed: readonly string[],
  subjectPack: string,
  suggested: readonly string[]
): string[] {
  const prefix = subjectPack ? `${subjectPack}.` : "";
  const suggestedSet = new Set(suggested);
  return installed.filter(
    (type) => (prefix !== "" && type.startsWith(prefix)) || suggestedSet.has(type)
  );
}
