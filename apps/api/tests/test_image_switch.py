"""IMAGE_GEN_ENABLED: tắt tạo hình AI khi worker hình chưa nghiệm thu."""

from sqlalchemy import func, select

from app.core.config import Settings, settings
from app.domains.lectures.models import Lecture, LectureJob, LectureStatus

SLIDE = {"slide_id": "s1", "slide_number": 1, "title": "Chiếc lá", "image_hint": "Chiếc lá"}


async def _lecture(db, user) -> Lecture:
    lecture = Lecture(
        user_id=user.id,
        title="Bài",
        status=LectureStatus.SLIDES_READY,
        deck_json={"deck_title": "Bài", "slides": [SLIDE]},
    )
    db.add(lecture)
    await db.commit()
    return lecture


def test_defaults():
    assert Settings.model_fields["IMAGE_GEN_ENABLED"].default is True
    assert Settings.model_fields["IMAGE_GEN_MODEL"].default == "black-forest-labs/FLUX.2-klein-4B"


async def test_off_blocks_the_run_without_charging(
    client, db_session, normal_user, user_headers, monkeypatch
):
    monkeypatch.setattr(settings, "IMAGE_GEN_ENABLED", False)
    lecture = await _lecture(db_session, normal_user)
    url, user_id = f"/api/v1/lectures/{lecture.id}", normal_user.id

    response = await client.post(
        f"{url}/images", headers=user_headers, json={"slides": [{"slide_id": "s1"}]}
    )
    estimate = await client.get(f"{url}/estimate", headers=user_headers)

    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "not_ready"
    jobs = select(func.count()).select_from(LectureJob).where(LectureJob.user_id == user_id)
    assert await db_session.scalar(jobs) == 0
    await db_session.refresh(normal_user)
    assert normal_user.credit_balance == 30
    assert estimate.json()["image_generation_enabled"] is False


async def test_on_is_reported_to_the_web(client, db_session, normal_user, user_headers):
    lecture = await _lecture(db_session, normal_user)

    estimate = await client.get(f"/api/v1/lectures/{lecture.id}/estimate", headers=user_headers)

    assert estimate.json()["image_generation_enabled"] is True


async def test_teacher_can_still_remove_an_image(
    client, db_session, normal_user, user_headers, monkeypatch
):
    monkeypatch.setattr(settings, "IMAGE_GEN_ENABLED", False)
    lecture = await _lecture(db_session, normal_user)

    response = await client.delete(
        f"/api/v1/lectures/{lecture.id}/slides/s1/image", headers=user_headers
    )

    assert response.status_code == 200, response.text
