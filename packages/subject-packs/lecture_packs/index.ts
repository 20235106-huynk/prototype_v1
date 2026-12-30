/** Phần giao diện của các gói môn. Thêm khối: tạo trong thư mục của môn rồi thêm vào đây. */
import { defineBlock, type BlockModule } from "@lecture/design-system";
import { AnnotatedExcerpt, AnnotatedExcerptEditor } from "./literature/AnnotatedExcerpt";
import { Checklist, ChecklistEditor } from "./literature/ChecklistBlock";
import {
  checklistHeight,
  checklistProblems,
  checklistText,
  isChecklist,
  newChecklist,
} from "./literature/checklist";
import {
  excerptHeight,
  excerptProblems,
  excerptText,
  isExcerpt,
  newExcerpt,
} from "./literature/excerpt";

export const BLOCK_MODULES: readonly BlockModule[] = [
  defineBlock({
    type: "literature.annotated_excerpt",
    label: "Đoạn trích có chú giải",
    description: "Trích dẫn thơ hoặc văn kèm chú giải từng cụm từ.",
    create: newExcerpt,
    accepts: isExcerpt,
    Canvas: AnnotatedExcerpt,
    height: excerptHeight,
    text: excerptText,
    problems: excerptProblems,
    Editor: AnnotatedExcerptEditor,
  }),
  defineBlock({
    type: "literature.checklist",
    label: "Bảng kiểm",
    description: "Danh sách tiêu chí để học sinh tự đối chiếu và đánh giá.",
    create: newChecklist,
    accepts: isChecklist,
    Canvas: Checklist,
    height: checklistHeight,
    text: checklistText,
    problems: checklistProblems,
    Editor: ChecklistEditor,
  }),
];
