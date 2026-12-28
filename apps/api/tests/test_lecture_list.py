"""Test GET /lectures: đủ bài cũ, đúng lần chạy, không đọc nội dung slide."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.domains.lectures.models import Lecture, LectureJob, LectureJobStatus, RunKind

LECTURES = "/api/v1/lectures"
HEAVY_COLUMNS = ("deck_json", "deck_previous_json", "outline_json", "deck_snapshot", "run_input")
START = datetime(2026, 1, 1, tzinfo=UTC)


def _lecture(user, number: int) -> Lecture:
    return Lecture(
        user_id=user.id,
        title=f"Bài {number}",
        deck_json={"slides": []},
        created_at=START + timedelta(days=number),
    )


async def test_list_returns_old_lectures_newest_first(
    client, db_session, normal_user, admin_user, user_headers
):
    db_session.add_all([_lecture(normal_user, n) for n in range(60)])
    db_session.add(_lecture(admin_user, 99))
    await db_session.commit()
    db_session.expunge_all()

    response = await client.get(LECTURES, headers=user_headers)

    assert response.status_code == 200, response.text
    assert [item["title"] for item in response.json()] == [f"Bài {n}" for n in reversed(range(60))]


async def test_list_has_runs_without_reading_slide_content(
    client, db_session, normal_user, user_headers
):
    lecture = _lecture(normal_user, 1)
    db_session.add(lecture)
    await db_session.commit()
    common = {"lecture_id": lecture.id, "user_id": normal_user.id, "deck_snapshot": {"slides": []}}
    db_session.add_all(
        [
            LectureJob(
                kind=RunKind.VIDEO,
                status=LectureJobStatus.COMPLETED,
                video_key="lectures/a.mp4",
                created_at=START,
                **common,
            ),
            LectureJob(
                kind=RunKind.IMAGE,
                status=LectureJobStatus.GENERATING_IMAGES,
                progress=40,
                target_slide_ids=["s1"],
                run_input={"prompts": {"s1": "x"}},
                created_at=START + timedelta(hours=1),
                **common,
            ),
        ]
    )
    await db_session.commit()
    db_session.expunge_all()
    statements: list[str] = []

    def record(_connection, _cursor, statement, *_):
        statements.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        response = await client.get(LECTURES, headers=user_headers)
    finally:
        event.remove(Engine, "before_cursor_execute", record)

    assert response.status_code == 200, response.text
    [item] = response.json()
    assert item["has_video"] is True
    assert item["last_failed_run"] is None
    active = item["active_run"]
    assert (active["kind"], active["progress"], active["target_slide_ids"]) == ("image", 40, ["s1"])
    sql = " ".join(statements)
    assert "lecture_jobs" in sql
    assert [name for name in HEAVY_COLUMNS if name in sql] == []


async def test_list_has_the_latest_failed_run(client, db_session, normal_user, user_headers):
    lecture = _lecture(normal_user, 1)
    db_session.add(lecture)
    await db_session.commit()
    db_session.add(
        LectureJob(
            lecture_id=lecture.id,
            user_id=normal_user.id,
            kind=RunKind.SLIDES,
            status=LectureJobStatus.FAILED,
            error_message="Hỏng",
        )
    )
    await db_session.commit()
    db_session.expunge_all()

    [item] = (await client.get(LECTURES, headers=user_headers)).json()

    assert item["last_failed_run"]["error_message"] == "Hỏng"
    assert (item["active_run"], item["has_video"]) == (None, False)
