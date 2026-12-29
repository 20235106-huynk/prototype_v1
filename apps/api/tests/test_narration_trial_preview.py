"""Kiểm thử khóa cho fe19-read-api: nghe thử cách đọc chưa lưu và lời đọc chính tả chuẩn."""

import base64
import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.runpod import RunpodQueueClient
from app.domains.auth.models import User
from app.domains.lectures.composer import LectureComposer
from app.domains.lectures.models import Lecture, LectureStatus
from app.domains.lectures.source import narration_source_hash
from app.domains.pronunciations.models import Pronunciation
from app.domains.pronunciations.text import term_lookup_key
from app.media.slide_spec import SlideDeckSpec
from app.media.tts import TTSService
from tests.conftest import signed_key

LECTURES = "/api/v1/lectures"
WAV = TTSService._build_mock_wav(duration_sec=2.0)


def _deck(*scripts: str) -> dict[str, Any]:
    slides = [
        {"slide_id": f"s{i}", "slide_number": i, "title": f"Ý {i}", "narration_script": script}
        for i, script in enumerate(scripts, start=1)
    ]
    deck = SlideDeckSpec.model_validate({"deck_title": "Quang hợp", "slides": slides})
    for slide in deck.slides:
        if slide.narration_script:
            slide.narration_source_hash = narration_source_hash(slide)
    return deck.model_dump(mode="json")


async def _lecture(db: AsyncSession, user: User, *scripts: str) -> Lecture:
    lecture = Lecture(
        user_id=user.id,
        title="Quang hợp",
        deck_json=_deck(*scripts),
        status=LectureStatus.SLIDES_READY,
    )
    db.add(lecture)
    await db.commit()
    return lecture


async def _add_pronunciation(
    db: AsyncSession, user: User, term: str, reading: str | None
) -> Pronunciation:
    row = Pronunciation(
        user_id=user.id,
        term=term,
        term_key=term_lookup_key(term),
        reading=reading,
    )
    db.add(row)
    await db.commit()
    return row


@pytest.fixture
def sent_to_tts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Bắt phần chữ thực sự gửi sang TTS (sau khi tách câu và áp danh sách cách đọc)."""
    texts: list[str] = []

    async def fake_run(self: RunpodQueueClient, payload: dict[str, Any], **_options: Any) -> dict:
        texts.append(str(payload["text"]))
        return {"audio_base64": base64.b64encode(WAV).decode(), "format": "wav"}

    monkeypatch.setattr(settings, "TTS_MOCK_MODE", False)
    monkeypatch.setattr(settings, "TTS_PROVIDER", "runpod_queue")
    monkeypatch.setattr(RunpodQueueClient, "run_and_wait", fake_run)
    return texts


# --- Nghe thử với cách đọc chưa lưu (trial) ---


async def test_trial_reads_only_first_matching_sentence_and_overrides_without_saving(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    sent_to_tts: list[str],
):
    script = (
        "Bài học hôm nay giúp học sinh hiểu rõ quá trình chuyển hóa năng lượng trong tế bào. "
        "Trong pha sáng của quang hợp, màng thylakoid tổng hợp ATP nhờ năng lượng ánh sáng. "
        "Sau đó phân tử ATP này tiếp tục cung cấp năng lượng cho pha tối tạo thành đường."
    )
    lecture = await _lecture(db_session, normal_user, script)
    await _add_pronunciation(db_session, normal_user, "ATP", "a-tê-pê")
    await _add_pronunciation(db_session, normal_user, "thylakoid", "thai-la-cô-ít")

    resp = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s1", "trial": {"term": "ATP", "reading": "ây-ti-pi"}},
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["slide_id"] == "s1"
    assert signed_key(body["audio_url"]).startswith(f"lectures/{lecture.id}/audio/")
    # Chỉ đọc câu đầu tiên chứa ATP; trial thắng mục đã lưu cùng khóa, mục khác vẫn áp dụng.
    assert sent_to_tts == [
        "Trong pha sáng của quang hợp, màng thai-la-cô-ít tổng hợp ây-ti-pi nhờ năng lượng ánh sáng."
    ]

    # Không ghi hoặc sửa gì trong bảng pronunciations.
    rows = (
        await db_session.scalars(
            select(Pronunciation)
            .where(Pronunciation.user_id == normal_user.id)
            .order_by(Pronunciation.term)
        )
    ).all()
    assert [(row.term, row.reading) for row in rows] == [
        ("ATP", "a-tê-pê"),
        ("thylakoid", "thai-la-cô-ít"),
    ]


async def test_trial_supports_unsaved_term_and_case_insensitive_override(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    sent_to_tts: list[str],
):
    lecture = await _lecture(
        db_session,
        normal_user,
        (
            "Hôm nay chúng ta tìm hiểu cách viết chương trình cơ bản bằng ngôn ngữ python hiện đại. "
            "Ngoài ra học sinh cũng làm quen thêm với nhiều công cụ hỗ trợ học tập khác nữa."
        ),
        (
            "Quá trình quang hợp diễn ra trong lục lạp của tế bào thực vật ở lá cây xanh. "
            "Ánh sáng được sắc tố trên màng thylakoid hấp thụ để khởi đầu phản ứng hóa học."
        ),
    )
    await _add_pronunciation(db_session, normal_user, "Python", "pi-thôn")

    # Mục không viết hoa toàn bộ ghi đè mục đã lưu cùng term_lookup_key (Python <-> python).
    resp_override = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s1", "trial": {"term": "  python  ", "reading": "  pai-thơn  "}},
    )
    assert resp_override.status_code == 200, resp_override.text

    # Mục chưa có trong danh sách vẫn được áp dụng tạm thời mà không lưu vào DB.
    resp_new = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s2", "trial": {"term": "thylakoid", "reading": "thai-la-cô-ít"}},
    )
    assert resp_new.status_code == 200, resp_new.text

    assert sent_to_tts == [
        "Hôm nay chúng ta tìm hiểu cách viết chương trình cơ bản bằng ngôn ngữ pai-thơn hiện đại.",
        "Ánh sáng được sắc tố trên màng thai-la-cô-ít hấp thụ để khởi đầu phản ứng hóa học.",
    ]

    rows = (
        await db_session.scalars(
            select(Pronunciation).where(Pronunciation.user_id == normal_user.id)
        )
    ).all()
    assert [(row.term, row.reading) for row in rows] == [("Python", "pi-thôn")]


@pytest.mark.parametrize(
    "script",
    [
        pytest.param(
            "Trong thí nghiệm minh họa này, ký hiệu atp viết thường không phải phân tử năng lượng.",
            id="all-caps-does-not-match-lowercase",
        ),
        pytest.param(
            "Enzym ATPase xúc tác phản ứng thủy phân liên kết cao năng trong tế bào sống.",
            id="whole-word-boundary",
        ),
    ],
)
async def test_trial_all_caps_and_whole_word_matching_returns_409(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    sent_to_tts: list[str],
    script: str,
):
    lecture = await _lecture(db_session, normal_user, script)

    resp = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s1", "trial": {"term": "ATP", "reading": "ây-ti-pi"}},
    )

    assert resp.status_code == 409, resp.text
    detail = resp.json()["detail"]
    assert detail["code"] == "term_not_found"
    assert detail["slide_ids"] == ["s1"]
    assert isinstance(detail["message"], str) and detail["message"].strip()
    assert sent_to_tts == []
    await db_session.refresh(normal_user)
    assert (normal_user.daily_preview_count, normal_user.credit_balance) == (0, 30)


async def test_trial_missing_term_returns_409_and_does_not_charge_quota_or_credit(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    sent_to_tts: list[str],
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 0)
    lecture = await _lecture(
        db_session,
        normal_user,
        "Lá cây xanh hấp thụ ánh sáng mặt trời để thực hiện quá trình quang hợp tự nhiên.",
    )

    resp = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={
            "slide_id": "s1",
            "expected_cost": 1,
            "trial": {"term": "thylakoid", "reading": "thai-la-cô-ít"},
        },
    )

    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"]["code"] == "term_not_found"
    assert sent_to_tts == []
    await db_session.refresh(normal_user)
    assert (normal_user.daily_preview_count, normal_user.credit_balance) == (0, 30)


@pytest.mark.parametrize(
    "trial",
    [
        pytest.param({"term": "ATP", "reading": ""}, id="empty-reading"),
        pytest.param({"term": "ATP", "reading": "   \t\n  "}, id="whitespace-reading"),
        pytest.param({"term": "ATP", "reading": "a" * 201}, id="reading-too-long"),
        pytest.param({"term": "", "reading": "a-tê-pê"}, id="empty-term"),
        pytest.param({"term": "   ", "reading": "a-tê-pê"}, id="whitespace-term"),
        pytest.param({"term": "a" * 121, "reading": "a-tê-pê"}, id="term-too-long"),
    ],
)
async def test_trial_invalid_term_or_reading_returns_422(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    sent_to_tts: list[str],
    trial: dict[str, str],
):
    lecture = await _lecture(
        db_session,
        normal_user,
        "Trong pha sáng của quang hợp, tế bào tổng hợp ATP nhờ năng lượng ánh sáng.",
    )

    resp = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s1", "trial": trial},
    )

    assert resp.status_code == 422, resp.text
    assert sent_to_tts == []
    await db_session.refresh(normal_user)
    assert normal_user.daily_preview_count == 0


async def test_repeating_same_trial_reuses_audio_without_counting_second_preview(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    sent_to_tts: list[str],
):
    lecture = await _lecture(
        db_session,
        normal_user,
        (
            "Bài học hôm nay giúp học sinh hiểu rõ quá trình chuyển hóa năng lượng trong tế bào. "
            "Trong pha sáng của quang hợp, tế bào tổng hợp ATP nhờ năng lượng ánh sáng."
        ),
    )
    url = f"{LECTURES}/{lecture.id}/narration/preview"

    first = await client.post(
        url,
        headers=user_headers,
        json={"slide_id": "s1", "trial": {"term": "ATP", "reading": "ây-ti-pi"}},
    )
    again = await client.post(
        url,
        headers=user_headers,
        json={"slide_id": "s1", "trial": {"term": "ATP", "reading": "ây-ti-pi"}},
    )

    assert first.status_code == 200, first.text
    assert again.status_code == 200, again.text
    assert signed_key(first.json()["audio_url"]) == signed_key(again.json()["audio_url"])
    assert len(sent_to_tts) == 1
    await db_session.refresh(normal_user)
    assert normal_user.daily_preview_count == 1

    # Đổi sang cách đọc khác thì hash đổi và đọc lượt mới.
    changed = await client.post(
        url,
        headers=user_headers,
        json={"slide_id": "s1", "trial": {"term": "ATP", "reading": "a-tê-pê"}},
    )
    assert changed.status_code == 200, changed.text
    assert signed_key(changed.json()["audio_url"]) != signed_key(first.json()["audio_url"])
    assert len(sent_to_tts) == 2
    await db_session.refresh(normal_user)
    assert normal_user.daily_preview_count == 2


async def test_trial_over_quota_respects_expected_cost_and_charges_credit(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    sent_to_tts: list[str],
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "DAILY_FREE_NARRATION_PREVIEWS", 0)
    lecture = await _lecture(
        db_session,
        normal_user,
        (
            "Bài học hôm nay giúp học sinh hiểu rõ quá trình chuyển hóa năng lượng trong tế bào. "
            "Trong pha sáng của quang hợp, tế bào tổng hợp ATP nhờ năng lượng ánh sáng."
        ),
    )
    url = f"{LECTURES}/{lecture.id}/narration/preview"
    trial = {"term": "ATP", "reading": "ây-ti-pi"}

    refused = await client.post(
        url,
        headers=user_headers,
        json={"slide_id": "s1", "expected_cost": 0, "trial": trial},
    )
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "cost_changed")
    assert sent_to_tts == []
    await db_session.refresh(normal_user)
    assert (normal_user.daily_preview_count, normal_user.credit_balance) == (0, 30)

    paid = await client.post(
        url,
        headers=user_headers,
        json={"slide_id": "s1", "expected_cost": 1, "trial": trial},
    )
    assert paid.status_code == 200, paid.text
    assert sent_to_tts == [
        "Trong pha sáng của quang hợp, tế bào tổng hợp ây-ti-pi nhờ năng lượng ánh sáng."
    ]
    await db_session.refresh(normal_user)
    assert (normal_user.daily_preview_count, normal_user.credit_balance) == (1, 29)

    # Nghe lại cùng trial đã lưu thì miễn phí, không xét expected_cost và không trừ thêm credit.
    cached = await client.post(
        url,
        headers=user_headers,
        json={"slide_id": "s1", "expected_cost": 0, "trial": trial},
    )
    assert cached.status_code == 200, cached.text
    assert signed_key(cached.json()["audio_url"]) == signed_key(paid.json()["audio_url"])
    await db_session.refresh(normal_user)
    assert (normal_user.daily_preview_count, normal_user.credit_balance) == (1, 29)


async def test_preview_without_trial_keeps_reading_full_slide(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
    user_headers: dict[str, str],
    sent_to_tts: list[str],
):
    script = (
        "Bài học hôm nay giúp học sinh hiểu rõ quá trình chuyển hóa năng lượng trong tế bào. "
        "Trong pha sáng của quang hợp, tế bào tổng hợp ATP nhờ năng lượng ánh sáng."
    )
    lecture = await _lecture(db_session, normal_user, script)
    await _add_pronunciation(db_session, normal_user, "ATP", "a-tê-pê")

    resp = await client.post(
        f"{LECTURES}/{lecture.id}/narration/preview",
        headers=user_headers,
        json={"slide_id": "s1"},
    )

    assert resp.status_code == 200, resp.text
    assert resp.json()["slide_id"] == "s1"
    assert sent_to_tts == [
        "Bài học hôm nay giúp học sinh hiểu rõ quá trình chuyển hóa năng lượng trong tế bào. "
        "Trong pha sáng của quang hợp, tế bào tổng hợp a-tê-pê nhờ năng lượng ánh sáng."
    ]


# --- Prompt write_narration: chính tả chuẩn ---


def _composer_with_answers(
    monkeypatch: pytest.MonkeyPatch, answers: list[str]
) -> tuple[LectureComposer, list[list[dict[str, str]]]]:
    recorded: list[list[dict[str, str]]] = []
    remaining = list(answers)

    async def create(*, messages: list[dict[str, str]], **_options: Any) -> Any:
        recorded.append([dict(message) for message in messages])
        content = json.dumps({"narration": remaining.pop(0)}, ensure_ascii=False)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    monkeypatch.setattr(settings, "LLM_MOCK_MODE", False)
    composer = LectureComposer()
    composer._client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    return composer, recorded


async def test_write_narration_accepts_standard_orthography_on_first_try(
    monkeypatch: pytest.MonkeyPatch,
):
    expected = (
        "Hiệu suất tăng 20%, cây hấp thụ CO₂ và áp dụng hệ thức a² + b² = c² "
        "cùng Python để tạo ATP."
    )
    composer, recorded = _composer_with_answers(monkeypatch, [expected])
    deck = SlideDeckSpec.model_validate(_deck("", ""))
    lecture = Lecture(title="Quang hợp", language="vi")

    script = await composer.write_narration(lecture=lecture, deck=deck, slide=deck.slides[0])

    assert script == expected
    assert len(recorded) == 1
    system_prompt = recorded[0][0]["content"]
    # Không còn yêu cầu viết công thức, đơn vị thành chữ phiên âm.
    assert "viết công thức, đơn vị" not in system_prompt.lower()
    assert "chính tả chuẩn" in system_prompt.lower() or "phiên âm" in system_prompt.lower()


@pytest.mark.parametrize(
    "bad_answer",
    [
        pytest.param(r"Ta tính diện tích bằng \(\frac{1}{2} a b\) rồi kết luận.", id="latex"),
        pytest.param("Trong quang hợp, CO₂ → O₂ dưới tác dụng của ánh sáng.", id="arrow"),
    ],
)
async def test_write_narration_retries_latex_and_arrow_with_updated_reminder(
    monkeypatch: pytest.MonkeyPatch,
    bad_answer: str,
):
    good_answer = "Hiệu suất tăng 20%, cây hấp thụ CO₂ để tạo ra O₂."
    composer, recorded = _composer_with_answers(monkeypatch, [bad_answer, good_answer])
    deck = SlideDeckSpec.model_validate(_deck("", ""))
    lecture = Lecture(title="Quang hợp", language="vi")

    script = await composer.write_narration(lecture=lecture, deck=deck, slide=deck.slides[0])

    assert script == good_answer
    assert len(recorded) == 2
    retry_prompt = recorded[1][-1]["content"]
    # Câu nhắc viết lại không còn bảo đổi mọi ký hiệu thành lời.
    assert "đổi mọi ký hiệu thành lời" not in retry_prompt.lower()
