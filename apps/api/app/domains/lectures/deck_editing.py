"""Lưu slide, khôi phục bản trước và mở lần chạy soạn lại một slide."""

from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.lectures.editing import ensure_slides_unlocked, invalid, lock_for_edit
from app.domains.lectures.models import Lecture, LectureJob, RunKind
from app.domains.lectures.runs import FINISHED_STATUSES, conflict, start_run
from app.domains.lectures.schemas import SaveDeckRequest, SlideInput
from app.domains.lectures.slide_images import deck_of, find_slide
from app.domains.lectures.source import narration_source_hash
from app.media.slide_spec import SlideDeckSpec, SlideSpec, resolve_theme

# "Nội dung" của slide: đổi một trong các trường này mới tính là giáo viên đã sửa.
# Gợi ý hình, lời đọc và nút "Tôi đã kiểm tra" không tính.
CONTENT_FIELDS = (
    "layout",
    "title",
    "subtitle",
    "bloom_level",
    "bullets",
    "left_column",
    "right_column",
    "formula_latex",
    "code_block",
    "code_language",
    "callout",
    "elements",
    "speaker_notes",
)


def _content(slide: SlideSpec | SlideInput) -> list:
    """Ô trống, dòng trống (web tự bỏ khi gửi) coi như không có, để không báo sửa nhầm."""
    values = []
    for field in CONTENT_FIELDS:
        value = getattr(slide, field)
        if isinstance(value, list):
            value = [item for item in value if not isinstance(item, str) or item.strip()]
        values.append(value or None)
    return values


def _is_running(lecture: Lecture, *kinds: RunKind) -> bool:
    return any(j.kind in kinds and j.status not in FINISHED_STATUSES for j in lecture.jobs)


def _merge_slide(old: SlideSpec | None, new: SlideInput, number: int) -> SlideSpec:
    """Nội dung theo giáo viên; hình, âm thanh, đối chiếu, bản trước theo máy chủ."""
    data = new.model_dump(
        exclude={
            "slide_id",
            "narration_confirmed",
            "elements",
            "pause_after_sec",
            "hidden_from_video",
        }
    )
    data["elements"] = new.elements or []  # model_copy không kiểm tra lại nên phải giữ nguyên model
    if old is None:
        data["pause_after_sec"] = new.pause_after_sec
        data["hidden_from_video"] = bool(new.hidden_from_video)
        slide = SlideSpec(
            slide_id=str(uuid4()), slide_number=number, grounding_status="manual", **data
        )
    else:
        if "pause_after_sec" in new.model_fields_set:
            data["pause_after_sec"] = new.pause_after_sec
        if "hidden_from_video" in new.model_fields_set and new.hidden_from_video is not None:
            data["hidden_from_video"] = new.hidden_from_video
        slide = old.model_copy(update=data | {"slide_number": number})
        if _content(old) != _content(new):
            slide.teacher_edited = True

    if not slide.narration_script:
        slide.narration_edited, slide.narration_source_hash = False, None
        return slide
    changed = slide.narration_script != (old.narration_script if old else "")
    if changed:
        slide.narration_edited = True
    if changed or new.narration_confirmed:
        slide.narration_source_hash = narration_source_hash(slide)
    return slide


async def save_deck(db: AsyncSession, lecture_id: UUID, body: SaveDeckRequest) -> Lecture:
    lecture = await lock_for_edit(db, lecture_id, content_version=body.content_version)
    deck = deck_of(lecture)
    if deck is None:
        raise conflict("not_ready", "Bài giảng chưa có slide.")

    old = {slide.slide_id: slide for slide in deck.slides}
    sent = [slide.slide_id for slide in body.slides if slide.slide_id is not None]
    if len(set(sent)) != len(sent):
        raise invalid("Có slide bị gửi trùng.")
    if set(sent) - old.keys():
        raise invalid("Có slide không còn trong bài. Hãy tải lại trước khi lưu.")

    kept = [(old[s.slide_id], s) for s in body.slides if s.slide_id is not None]
    for before, s in kept:
        if s.elements is None:
            s.elements = before.elements
    changed = {before.slide_id for before, s in kept if _content(before) != _content(s)}
    ensure_slides_unlocked(lecture, changed | (old.keys() - set(sent)))
    if _is_running(lecture, RunKind.NARRATION) and any(
        before.narration_script != s.narration_script for before, s in kept
    ):
        raise conflict("content_locked", "AI đang viết lời đọc, chờ xong rồi hãy sửa lời đọc.")

    deck.slides = [
        _merge_slide(old.get(slide.slide_id), slide, number)
        for number, slide in enumerate(body.slides, start=1)
    ]
    deck.deck_title = body.deck_title
    # Web luôn gửi tên màu đang dùng; chỉ đổi khi khác, để không mất màu riêng của bộ slide.
    if body.theme_name and body.theme_name != deck.theme.name:
        deck.theme = resolve_theme(body.theme_name)
    return await _commit_deck(db, lecture, deck)


async def _commit_deck(db: AsyncSession, lecture: Lecture, deck: SlideDeckSpec) -> Lecture:
    lecture.deck_json = deck.model_dump(mode="json")
    lecture.content_version += 1
    await db.commit()
    return lecture


async def restore_deck(db: AsyncSession, lecture_id: UUID) -> Lecture:
    """Đổi chỗ cả bộ slide với bản trước; gọi hai lần thì về như cũ."""
    lecture = await lock_for_edit(db, lecture_id, content_version=None)
    if _is_running(lecture, RunKind.IMAGE, RunKind.SLIDE_REWRITE, RunKind.NARRATION):
        raise conflict("content_locked", "AI đang làm trên bộ slide này, chờ xong đã.")
    previous = lecture.deck_previous_json
    if previous is None:
        raise conflict("not_ready", "Chưa có bộ slide trước để khôi phục.")
    lecture.deck_previous_json, lecture.deck_json = lecture.deck_json, previous
    lecture.slides_source_hash = previous.get("outline_hash")
    lecture.content_version += 1
    await db.commit()
    return lecture


async def restore_slide(db: AsyncSession, lecture_id: UUID, slide_id: str) -> Lecture:
    """Đổi chỗ một slide với previous_slide của nó, giữ nguyên mã và vị trí."""
    lecture = await lock_for_edit(db, lecture_id, content_version=None)
    ensure_slides_unlocked(lecture, {slide_id})
    deck = deck_of(lecture)
    current = find_slide(deck, slide_id)
    if current.previous_slide is None:
        raise conflict("not_ready", "Slide này chưa có bản trước để khôi phục.")
    restored = SlideSpec.model_validate(current.previous_slide)
    if (
        _is_running(lecture, RunKind.NARRATION)
        and restored.narration_script != current.narration_script
    ):
        raise conflict("content_locked", "AI đang viết lời đọc, chờ xong rồi hãy khôi phục.")
    restored.slide_id, restored.slide_number = current.slide_id, current.slide_number
    restored.pause_after_sec = current.pause_after_sec
    restored.hidden_from_video = current.hidden_from_video
    restored.voice_takes = current.voice_takes  # có đủ các lần đọc lại của bản trước
    restored.previous_slide = current.model_dump(mode="json", exclude={"previous_slide"})
    deck.slides = [restored if s.slide_id == slide_id else s for s in deck.slides]
    return await _commit_deck(db, lecture, deck)


async def request_rewrite(db: AsyncSession, lecture: Lecture, slide_id: str) -> LectureJob:
    """Mở lần chạy soạn lại một slide, thu COST_SLIDE_REWRITE."""
    find_slide(deck_of(lecture), slide_id)
    return await start_run(
        db,
        lecture_id=lecture.id,
        kind=RunKind.SLIDE_REWRITE,
        target_slide_ids=[slide_id],
    )
