# Intent: prepare-conflict

Problem: PrepareStep.tsx copies the lesson into a form once, but saves with the newest content_version that SSE delivered. If another tab changed the lesson meanwhile, saving overwrites that change without a 409 (against spec/11 section 4.2 rule 4). The form is also lost when the teacher switches to another step.

Wanted:
- Lesson or source changed elsewhere while the teacher is editing: tell them, keep what they typed, let them choose.
- Only other parts of the lecture changed (outline, slides, narration, an AI run finished): save normally, no false 409.
- Switching steps and coming back keeps the lesson fields.

Out of scope: which step opens first, SendStep, the API, keeping an unsaved material or page choice across steps, merging the duplicated material picker.
