"""Lệnh thêm cho AI và bước kiểm tra trích dẫn nguyên văn của gói Ngữ văn."""

from __future__ import annotations

from collections.abc import Sequence

from app.media.slide_spec import SlideSpec, SourceQuoteElement, visible_elements
from app.ports import (
    Chapter,
    Issue,
    PackContext,
    PromptAddition,
    SourceText,
    SubjectHooks,
)
from lecture_packs.literature.blocks import AnnotatedExcerptElement
from lecture_packs.shared.quotes import SourceIndex

_GUIDANCE_LESSON_TYPES = frozenset({"reading", "review"})
_CHECKLIST_LESSON_TYPES = frozenset({"writing", "speaking"})

_VERBATIM_RULE = (
    "Chỉ trích dẫn nguyên văn từ tài liệu nguồn và giữ đúng ngắt dòng của thơ; "
    "nếu tài liệu thiếu văn bản gốc thì để trống, tuyệt đối không tự sáng tác thơ hay văn."
)

_OUTLINE_RULES: dict[str, str] = {
    "reading": (
        "Tiết đọc hiểu: đi từ khởi động, tri thức ngữ văn hoặc bối cảnh sang khám phá văn bản "
        "bằng dẫn chứng nguyên văn, tổng kết giá trị nội dung – nghệ thuật rồi kết nối. "
        "Mỗi hoạt động là một phần; riêng khám phá văn bản được chia tối đa ba phần. "
        "Phần nào phân tích, tổng kết hay viết về văn bản cũng phải ghi kèm mã mục chứa "
        "nguyên văn văn bản, không chỉ ghi mã mục câu hỏi."
    ),
    "vietnamese": (
        "Tiết Tiếng Việt: mở đầu bằng ngữ liệu trong tài liệu, rút ra quy tắc ngôn ngữ, "
        "dành trọng tâm cho thực hành bài tập rồi kết thúc bằng viết ngắn vận dụng."
    ),
    "writing": (
        "Tiết viết: nêu rõ yêu cầu kiểu bài và ngữ liệu mẫu có trong tài liệu, hướng dẫn "
        "quy trình tìm ý và lập dàn ý, tổ chức viết đoạn hoặc bài rồi tự sửa theo tiêu chí."
    ),
    "speaking": (
        "Tiết nói – nghe: xác định đề tài và người nghe, hướng dẫn chuẩn bị dàn ý nói, "
        "dành trọng tâm cho trình bày và lắng nghe rồi phản hồi, nhận xét."
    ),
    "review": (
        "Tiết ôn tập: khởi động nhanh, hệ thống hóa đặc trưng thể loại hoặc kiến thức trọng tâm "
        "trong tài liệu, thực hành tổng hợp rồi dặn dò ôn luyện."
    ),
}

_CHAPTER_RULES: dict[str, dict[str, str]] = {
    "reading": {
        "opening": (
            "Khởi động, giới thiệu tri thức ngữ văn, tác giả, xuất xứ hoặc hoàn cảnh sáng tác "
            "đúng theo tài liệu; thiếu thông tin nào thì bỏ qua, không tự suy diễn."
        ),
        "knowledge": (
            "Khám phá văn bản bám sát câu hỏi tìm hiểu bài và dẫn chứng nguyên văn trong tài liệu."
        ),
        "practice": (
            "Tổng kết giá trị nội dung và đặc sắc nghệ thuật của văn bản dựa trên các dẫn chứng "
            "đã khai thác. Chỉ chốt lại ngắn gọn và hỏi kiểm tra, không ra lại các bài tập "
            "đã làm ở phần khám phá."
        ),
        "application": (
            "Kết nối đọc – viết hoặc liên hệ trải nghiệm thực tế bằng nhiệm vụ ngắn gọn."
        ),
    },
    "vietnamese": {
        "opening": (
            "Đưa ngữ liệu mẫu lấy nguyên văn từ tài liệu (có thể dùng source_quote) để học sinh "
            "quan sát hiện tượng ngôn ngữ."
        ),
        "knowledge": (
            "Rút ra quy tắc, đặc điểm và tác dụng của đơn vị tiếng Việt đúng theo tài liệu."
        ),
        "practice": (
            "Đưa bài tập thực hành lấy từ tài liệu, giữ nguyên câu ngữ liệu và yêu cầu đề bài."
        ),
        "application": (
            "Giao yêu cầu viết ngắn có vận dụng kiến thức tiếng Việt vừa học."
        ),
    },
    "writing": {
        "opening": (
            "Nêu yêu cầu của kiểu bài và phân tích ngắn ngữ liệu mẫu có trong tài liệu."
        ),
        "knowledge": (
            "Trình bày quy trình viết và khung lập dàn ý rõ các phần theo tài liệu."
        ),
        "practice": (
            "Hướng dẫn học sinh viết đoạn hoặc bài theo dàn ý, nêu rõ đề bài từ tài liệu."
        ),
        "application": (
            "Hướng dẫn học sinh đọc lại, tự đánh giá và chỉnh sửa bài viết của mình."
        ),
    },
    "speaking": {
        "opening": (
            "Xác định rõ đề tài, mục đích nói và đối tượng người nghe theo tài liệu."
        ),
        "knowledge": (
            "Hướng dẫn chuẩn bị nội dung, lập ý nói và lưu ý về giọng điệu, cử chỉ."
        ),
        "practice": (
            "Tổ chức phần trình bày của người nói và nhiệm vụ ghi chép, lắng nghe của người nghe."
        ),
        "application": (
            "Tổ chức trao đổi, góp ý và tự rút kinh nghiệm sau phần trình bày."
        ),
    },
    "review": {
        "opening": (
            "Khởi động bằng câu hỏi gợi nhắc các văn bản hoặc kiến thức đã học trong bài/chương."
        ),
        "knowledge": (
            "Hệ thống hóa đặc trưng thể loại, kiến thức tiếng Việt và kiểu bài theo bảng so sánh "
            "hoặc sơ đồ ngắn gọn từ tài liệu."
        ),
        "practice": (
            "Đưa bài tập tổng hợp đọc hiểu, tiếng Việt hoặc viết ngắn bám sát tài liệu."
        ),
        "application": (
            "Dặn dò trọng tâm cần ôn tập và cách tự kiểm tra trước giờ kiểm tra."
        ),
    },
}


def _shorten(text: str, limit: int = 80) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return f"{cleaned[: limit - 1].rstrip()}…"


class LiteratureHooks(SubjectHooks):
    """Lệnh thêm cho AI và kiểm tra trích dẫn nguyên văn cho môn Ngữ văn."""

    def before_outline(self, ctx: PackContext, document_map: str) -> PromptAddition:
        lesson_type = ctx.lesson_type_id or "reading"
        lines = [
            _OUTLINE_RULES.get(lesson_type, _OUTLINE_RULES["reading"]),
            _VERBATIM_RULE,
        ]
        if lesson_type in _GUIDANCE_LESSON_TYPES:
            guidance = ctx.options.get("guidance", "open")
            if guidance == "closed":
                lines.append(
                    "Cách dẫn dắt: chốt sẵn các ý phân tích và nhận xét trọng tâm sau dẫn chứng."
                )
            else:
                lines.append(
                    "Cách dẫn dắt gợi mở: ưu tiên câu hỏi định hướng để học sinh tự khám phá, "
                    "không áp đặt cảm nhận sẵn kiểu văn mẫu."
                )
        if lesson_type in _CHECKLIST_LESSON_TYPES:
            checklist = ctx.options.get("checklist", True)
            if checklist is False:
                lines.append("Không cần dành riêng nội dung bảng kiểm đánh giá.")
        return PromptAddition(text="\n".join(lines))

    def chapter_prompt(
        self, ctx: PackContext, chapter: Chapter, source: SourceText
    ) -> PromptAddition:
        lesson_type = ctx.lesson_type_id or "reading"
        role_rules = _CHAPTER_RULES.get(lesson_type, _CHAPTER_RULES["reading"])
        lines: list[str] = []
        if role_rule := role_rules.get(chapter.activity):
            lines.append(role_rule)
        lines.append(_VERBATIM_RULE)

        if lesson_type in _GUIDANCE_LESSON_TYPES and chapter.activity in (
            "knowledge",
            "practice",
            "application",
        ):
            guidance = ctx.options.get("guidance", "open")
            if guidance == "closed":
                lines.append(
                    "Chốt sẵn các ý phân tích, nhận xét ngắn gọn sau mỗi dẫn chứng để học sinh dễ ghi nhớ."
                )
            else:
                lines.append(
                    "Dẫn dắt theo hướng gợi mở: đặt câu hỏi để học sinh tự cảm nhận và phân tích, "
                    "không viết sẵn lời bình áp đặt."
                )

        if lesson_type == "reading" and chapter.activity == "knowledge":
            annotations = ctx.options.get("annotations", True)
            if annotations is False:
                lines.append(
                    "Dùng khối literature.annotated_excerpt để trích nguyên văn văn bản giữ đúng "
                    "ngắt dòng, nhưng để trống danh sách chú giải (notes: [])."
                )
            else:
                lines.append(
                    "Dùng khối literature.annotated_excerpt để trích nguyên văn văn bản giữ đúng "
                    "ngắt dòng, kèm chú giải nghệ thuật (notes) cho những cụm từ tiêu biểu. "
                    "Mỗi target là một cụm từ liền nhau chép nguyên từ một dòng của đoạn trích; "
                    "phép đối thì viết hai chú giải cho hai vế, không ghép hai vế vào một target."
                )

        if lesson_type in _CHECKLIST_LESSON_TYPES and chapter.activity == "application":
            checklist = ctx.options.get("checklist", True)
            if checklist is False:
                lines.append("Không đưa bảng kiểm đánh giá trong phần này.")
            else:
                lines.append(
                    "Dùng khối literature.checklist để trình bày bảng kiểm tiêu chí đánh giá "
                    "ngắn gọn, rõ ràng."
                )

        return PromptAddition(text="\n".join(lines))

    def after_chapter(
        self,
        ctx: PackContext,
        chapter: Chapter,
        slides: Sequence[SlideSpec],
        source: SourceText,
    ) -> list[Issue]:
        source_index = SourceIndex.from_text(source.text)
        if source_index.is_empty:
            return []

        issues: list[Issue] = []
        for idx, slide in enumerate(slides):
            for element in visible_elements(slide):
                if isinstance(element, SourceQuoteElement):
                    result = source_index.check_quote(element.quote)
                    if result.status == "mismatch":
                        issues.append(
                            Issue(
                                message=(
                                    "Trích dẫn không khớp nguyên văn tài liệu: "
                                    f'"{_shorten(result.segment)}".'
                                ),
                                index=idx,
                            )
                        )
                    elif result.status == "joined_lines":
                        issues.append(
                            Issue(
                                message=(
                                    "Trích dẫn bị gộp dòng, lệch ngắt dòng so với tài liệu gốc: "
                                    f'"{_shorten(result.segment)}".'
                                ),
                                index=idx,
                            )
                        )
                elif isinstance(element, AnnotatedExcerptElement):
                    for line in element.lines:
                        if not line.strip():
                            continue
                        result = source_index.check_quote(line)
                        if result.status == "mismatch":
                            issues.append(
                                Issue(
                                    message=(
                                        "Đoạn trích không khớp nguyên văn tài liệu ở câu: "
                                        f'"{_shorten(line)}".'
                                    ),
                                    index=idx,
                                )
                            )
                            break
                        if result.status == "joined_lines":
                            issues.append(
                                Issue(
                                    message=(
                                        "Đoạn trích bị gộp dòng, lệch ngắt dòng so với tài liệu "
                                        f'gốc ở câu: "{_shorten(line)}".'
                                    ),
                                    index=idx,
                                )
                            )
                            break

                    if element.notes:
                        excerpt_index = SourceIndex.from_text("\n".join(element.lines))
                        missing = [
                            note.target
                            for note in element.notes
                            if not excerpt_index.contains_phrase(note.target)
                        ]
                        if missing:
                            quoted = ", ".join(f'"{target}"' for target in missing)
                            issues.append(
                                Issue(
                                    message=(
                                        "Chú giải nhắc tới cụm từ không có trong đoạn trích: "
                                        f"{quoted}."
                                    ),
                                    index=idx,
                                )
                            )

        return issues
