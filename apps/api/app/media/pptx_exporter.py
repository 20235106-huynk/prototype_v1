"""Xuất bộ slide thành file PowerPoint 16:9 để giáo viên đứng lớp khi không có mạng."""

from app.media.slide_spec import SlideDeckSpec


class PPTXExporter:
    # TODO(PR-PIPE-07): Dựng slide 13.333 x 7.5 inch theo màu của deck.theme và đủ 8 bố cục,
    # xuất công thức Toán thành ảnh PNG sắc nét kèm mã LaTeX ở Notes, có dòng nguồn ở chân trang.
    # Chỗ thiếu hình là ô giữ chỗ hình thật của PowerPoint.
    # Phần Notes chỉ chứa speaker_notes (+ mã LaTeX công thức nếu có), không chứa lời đọc video.
    def export(self, deck: SlideDeckSpec, slide_images: dict[int, bytes] | None = None) -> bytes:
        """Trả về nội dung file .pptx. slide_images: số thứ tự slide -> ảnh của slide đó."""
        raise NotImplementedError("PR-PIPE-07")
