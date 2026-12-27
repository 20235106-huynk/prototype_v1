# Plan: reading-fixes
## Goal
Stop and say so when reading fails; a reading put back in the queue counts as not started.
## Steps
1. NewLecture.tsx, prepare(): after readChosenPages, setMaterial and return null unless indexing_status is "ready"; set `waiting` only for "processing", and the new failure notice for "failed".
2. NewLecture.tsx: when the reading that `waiting` waits for ends as "failed", show the same notice. Notice (danger Alert, where the "Đang đợi đọc xong tài liệu" one is): title "Chưa đọc được tài liệu", text: the material's indexing_error, then "Bạn bấm Đọc lại ở phần tài liệu phía trên, đọc xong thì bấm lại nút vừa chọn." One small state is enough (for example the id of the material that failed). The notice disappears when the teacher presses a step button again, chooses another material, or the material is no longer "failed". Update the comment of prepare() (it lists when null is returned).
3. workers/materials.py, index_material_job: on asyncio.CancelledError (worker shutdown; a timeout arrives as TimeoutError) set indexing_started_at = None and refresh indexing_updated_at through _touch, then raise the same error. ReadingStopped (replaced or deleted meanwhile) and DB_ERRORS there must not hide the CancelledError: log DB errors, ignore ReadingStopped. Update the docstring.
4. Comments and UI text in Vietnamese, short, saying why. Commit message in English.
## Files
- apps/web/src/features/create-lecture/NewLecture.tsx
- apps/api/app/workers/materials.py
## Locked
- .work/reading-fixes/
- apps/api/tests/test_material_indexing.py
## Check
cd apps/api && uvx ruff check . && uvx ruff format --check app/workers/materials.py && grep -q "CancelledError:" app/workers/materials.py && grep -q "Chưa đọc được tài liệu" ../web/src/features/create-lecture/NewLecture.tsx
## Example data
{"indexing_status": "failed", "indexing_error": "Hệ thống đang bận, chưa đọc được."}
## Risks
- pytest needs PostgreSQL, and typecheck needs packages: neither may run on this machine. The locked test runs in CI after review, so the check above proves little; read the code carefully.
- The effect that resumes a waiting step must still run it exactly once when reading succeeds.
