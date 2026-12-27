# Plan: lost-link
## Goal
One 409 code, `curriculum_unavailable`, for a curriculum lesson that cannot be linked.
## Steps
1. schemas.py ConflictDetail and packages/design-system/src/types/lecture.ts: add "curriculum_unavailable" (Vietnamese comment in schemas.py like its neighbours). Add it to the Literal of conflict() in runs.py too.
2. curriculum_fill.py get_usable_item: raise conflict("curriculum_unavailable", <the current message>) in both cases. Keep the two messages as they are: a lesson the user may not see must still look like one that does not exist. Remove imports that become unused; make sure importing runs.py there creates no import cycle.
3. save-lesson.ts: resend without the lesson only when `err.conflict?.code === "curriculum_unavailable"`. Update the comment there.
4. spec/06-api-and-realtime-events.md: the `curriculum_item_id` bullet (now "không thì 404 ... 422") and the list of reasons under "409 Conflict".
5. Comments in Vietnamese, short, saying why. Commit message in English.
## Files
- apps/api/app/domains/lectures/schemas.py
- apps/api/app/domains/lectures/runs.py
- apps/api/app/domains/lectures/curriculum_fill.py
- packages/design-system/src/types/lecture.ts
- apps/web/src/features/create-lecture/save-lesson.ts
- spec/06-api-and-realtime-events.md
## Locked
- .work/lost-link/
- apps/api/tests/test_curriculum_lecture.py
- apps/api/tests/test_outline_flow.py
## Check
node --experimental-strip-types --no-warnings .work/lost-link/accept.mjs && cd apps/api && uvx ruff check .
## Example data
Response body: {"detail": {"code": "curriculum_unavailable", "message": "Không tìm thấy bài trong chương trình.", "slide_ids": null}}
## Risks
- pytest needs PostgreSQL and must not run on this machine; the two locked test files run in CI after review.
- GET /curricula/{id} keeps its 404.
