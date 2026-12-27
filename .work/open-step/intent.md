# Intent: open-step

Problem: opening a lecture that has no outline yet lands on the empty Outline step. The teacher left while still filling in the Prepare step, so that is where they expect to return.

Wanted:
- A draft lecture opens at "Chuẩn bị".
- It still opens at "Dàn ý" when the teacher has just chosen "Tự viết dàn ý", when a run is active, or when the last run failed (the result or the retry is on that step).
- Pressing "Dừng" on the outline run does not throw the teacher back to "Chuẩn bị".
- Slides ready: opens at "Slide", also when they become ready while the page is open and the teacher has not picked a step.

Out of scope: the /lectures/new page and its ?draft= link, drafts of the forms, the API.
