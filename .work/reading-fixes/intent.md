# Intent: reading-fixes

Three problems found in the review of the background reading of long scans:
1. On /lectures/new, when the pages cannot be queued the API answers 200 with indexing_status "failed". NewLecture.tsx only stops for "processing", so it goes on and may even ask the teacher to accept a cost before the server refuses.
2. When a background reading that the teacher is waiting for fails, the notice next to the buttons just disappears. The error is shown at the top of the form, possibly off screen.
3. A worker that is shut down puts the job back in the queue, but indexing_started_at stays set. If the queue then takes longer than STALE_AFTER, the reaper takes the waiting job for a dead one.

Out of scope: PrepareStep, the reading itself, the reaper's rules.
