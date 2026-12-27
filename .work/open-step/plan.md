# Plan: open-step
## Goal
Choose the step a lecture opens at from its state, in one small pure function.
## Steps
1. New default-step.ts: only `import type`, no React, no runtime import (the check runs it with plain Node).
   - Move `Step` there from StepNav.tsx (StepNav imports it; update other imports, no re-export).
   - `defaultStep(lecture: Pick<Lecture, "status" | "active_run" | "last_failed_run">, startAtOutline: boolean): Step`: slides_ready -> "slides"; draft with no active_run, no last_failed_run and startAtOutline false -> "prepare"; everything else -> "outline".
   - Remove defaultStep from StepNav.tsx.
2. LectureWorkspace.tsx: state `startAtOutline`, initially from a new prop `startAtOutline: boolean`. Use defaultStep(lecture, startAtOutline) while the teacher has not chosen a step. In stop(), set it to true when the step on screen is "outline", before the reload, so that cancelling the outline run of a draft stays there. Do not use setChosenStep for this: a chosen step would stop the page from moving to the slides when they are ready.
3. app/(teacher)/(main)/lectures/[lectureId]/page.tsx: read searchParams (a Promise in Next 15, like params) and pass startAtOutline = step === "outline".
4. NewLecture.tsx: submitManual opens `/lectures/<id>?step=outline`. The other ways to open a lecture stay as they are.
5. Comments in Vietnamese, short, saying why. Commit message in English.
## Files
- apps/web/src/features/lecture-workspace/default-step.ts
- apps/web/src/features/lecture-workspace/StepNav.tsx
- apps/web/src/features/lecture-workspace/LectureWorkspace.tsx
- apps/web/src/features/create-lecture/NewLecture.tsx
- apps/web/src/app/(teacher)/(main)/lectures/[lectureId]/page.tsx
## Locked
- .work/open-step/
## Check
node --experimental-strip-types --no-warnings .work/open-step/accept.mjs
## Example data
See accept.mjs.
## Risks
- No packages are installed in this worktree and pnpm, typecheck and builds must not run on this machine. CI typechecks later, so read the types carefully.
- searchParams values can be string, string[] or undefined; only the exact string "outline" counts.
