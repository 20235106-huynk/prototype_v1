# Plan: isolated-cancel
## Goal
Cancelling kills the child at once and frees its thread; a machine that refuses the limits does not make every file "too heavy".
## Steps, all in isolated.py
1. run(): create a threading.Event, pass it to _run_child as its FIRST argument (`_run_child(cancelled, function, *args, **kwargs)`; the tests replace _run_child with that shape). On asyncio.CancelledError set the event and raise again.
2. _run_child(): wait for the reply in short steps (at most 0.2 s) until there is a reply, the event is set, or TIME_LIMIT_SEC (read the module constant at call time, use time.monotonic()) has passed. When cancelled, stop waiting; the existing finally kills the child. Nobody receives the result of a cancelled call, so any exception class will do, but do not log it as an error of the file. Do not start a child when the event is already set.
3. _run_child(): close `sender` also when process.start() fails.
4. _limit_memory(): never ask for more than the current hard limit of RLIMIT_AS. Writing oom_score_adj is only a preference: on OSError go on without it.
5. _child_main(): call _limit_memory() inside the try, so that any other failure there reaches the parent as RuntimeError (500 and a log), not as a heavy file. Not limiting memory must never pass silently.
6. Comments in Vietnamese, short, saying why. Commit message in English.
## Files
- apps/api/app/domains/materials/isolated.py
## Locked
- .work/isolated-cancel/
- apps/api/tests/conftest.py
- apps/api/tests/test_isolated_reading.py
## Check
uv run --no-project --with fastapi python .work/isolated-cancel/accept.py && cd apps/api && uvx ruff check . && uvx ruff format --check app/domains/materials/isolated.py
## Example data
See accept.py. It copies isolated.py next to small stand-ins for its imports, so it needs no database and none of the app's packages.
## Risks
- pytest needs PostgreSQL and must not run on this machine; the locked pytest files run in CI after review.
- The child is started by a forkserver: the event must not be sent to it, it stays in the parent.
