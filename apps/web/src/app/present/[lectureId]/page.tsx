/** Trang trình chiếu của một bài giảng. */
import React from "react";

export default function PresentPage(_props: { params: Promise<{ lectureId: string }> }) {
  // TODO(PR-FE-13): Lấy bài giảng theo lectureId rồi hiện PresenterView.
  return <main className="p-8 text-center text-fg-muted">Tính năng đang được xây dựng.</main>;
}
