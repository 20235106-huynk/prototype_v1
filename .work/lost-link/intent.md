# Intent: lost-link

Problem: when a curriculum lesson can no longer be linked, the API answers a plain 404 or 422. The web cannot tell that apart from any other 404/422 (deleted lecture, deleted material, bad page range), so save-lesson.ts resends without the lesson on all of them.

Wanted: the API says so with its own code, and the web removes the link only for that code. Every other error is shown to the teacher and nothing is resent.

Out of scope: who may link which lesson, GET /curricula/{id}, the notice the teacher sees after a link is lost.
