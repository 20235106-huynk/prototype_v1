# Plan: prepare-conflict
## Goal
Same behaviour for the Prepare form as outline-review/use-outline-draft.ts gives the outline. Read that file and OutlineStep.tsx first and follow their style.
## Steps
1. New lesson-draft.ts: pure functions, only `import type`, no React, no runtime import (the check runs it with plain Node).
   - `interface LessonSnapshot { lesson: LessonValues; materialId: string | null; pageStart: number | null; pageEnd: number | null }`: the lesson as the server holds it.
   - `interface LessonDraft { lectureId: string; values: LessonValues; base: LessonSnapshot; baseVersion: number }`.
   - `sameSnapshot(a, b): boolean`: compares content; the order of object keys must not matter, the order of arrays must.
   - `versionToSend(draft: LessonDraft | null, server: LessonSnapshot, serverVersion: number): number`: serverVersion when there is no draft or the server snapshot still equals draft.base, else draft.baseVersion.
   - `isConflicted(draft, server, serverVersion): boolean`: there is a draft and versionToSend differs from serverVersion.
2. New use-lesson-draft.ts: hook `useLessonDraft(lecture: Lecture | null)`, state shape like useOutlineDraft. Builds the snapshot with lessonFromLecture plus material_id, source_page_start, source_page_end. A draft of another lecture is ignored. Returns values (draft or server), version, edited, conflicted, change(values), touch() (start a draft with the current values if there is none; used when a material or pages are chosen), discard(), keep() (rebase on the current server lesson), rebase(result: Lecture) (keep the draft, base = result), saved().
3. LectureWorkspace.tsx: call the hook next to useOutlineDraft and pass `draft` to PrepareStep.
4. PrepareStep.tsx:
   - Take values from the draft instead of local state. Call touch() when the teacher picks a material or pages (not when the effect loads them).
   - save(): call saveLesson with `{ ...lecture, content_version: draft.version }`. If the source must be saved too, rebase() on the first result before saveSource, so that a failure there keeps the draft. When everything is saved, saved().
   - A version_conflict error (isVersionConflict in create-lecture/use-draft.ts) also reloads the lecture, so that the conflict notice appears.
   - While conflicted: show a warning like the one in OutlineStep.tsx ("Thông tin tiết dạy đã được đổi ở nơi khác", buttons "Giữ bản đang sửa" and "Bỏ, xem bản mới") and disable "Lưu thông tin". Discard also returns material and pages to the server's, including when only the source was chosen.
   - When there is a draft and no conflict, show a ghost button "Bỏ thay đổi chưa lưu" that does the same discard.
5. Comments and UI text in Vietnamese, short, saying why. Commit message in English.
## Files
- apps/web/src/features/lecture-workspace/lesson-draft.ts
- apps/web/src/features/lecture-workspace/use-lesson-draft.ts
- apps/web/src/features/lecture-workspace/LectureWorkspace.tsx
- apps/web/src/features/lecture-workspace/PrepareStep.tsx
## Locked
- .work/prepare-conflict/
## Check
node --experimental-strip-types --no-warnings .work/prepare-conflict/accept.mjs
## Example data
See accept.mjs: two snapshots of the same lesson whose renderOptions keys come in a different order are equal.
## Risks
- No packages are installed in this worktree and pnpm, typecheck and builds must not run on this machine. CI typechecks later, so read the types carefully.
- The effect in PrepareStep that loads the material must not start a draft, and must run again after a discard.
