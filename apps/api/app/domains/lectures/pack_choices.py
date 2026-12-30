"""Kiểm tra và làm sạch lựa chọn loại tiết, số phút hoạt động và tùy chọn gói môn."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.domains.lectures.editing import invalid
from app.domains.lectures.models import Lecture
from app.domains.lectures.outline_rules import apportion
from app.ports.contract import LessonType, SubjectManifest
from app.ports.registry import installed


def manifest_of(pack_id: str) -> SubjectManifest | None:
    """Bản khai của gói môn đang cắm, hoặc None nếu gói không cắm qua cổng."""
    module = installed().subjects.get(pack_id)
    return module.manifest if module is not None else None


def find_lesson_type(manifest: SubjectManifest, lesson_type_id: str) -> LessonType | None:
    return next((t for t in manifest.lesson_types if t.id == lesson_type_id), None)


def _check_lesson_type(
    manifest: SubjectManifest | None, lesson_type_id: str
) -> LessonType | None:
    if not lesson_type_id:
        return None
    if manifest is None:
        raise invalid("Gói môn học này không có loại tiết.")
    lesson_type = find_lesson_type(manifest, lesson_type_id)
    if lesson_type is None:
        raise invalid("Không tìm thấy loại tiết này trong gói môn học.")
    return lesson_type


def _check_activity_minutes(
    manifest: SubjectManifest | None,
    lesson_type_id: str,
    activity_minutes: Mapping[str, Any],
    duration_minutes: int,
) -> dict[str, int]:
    if not activity_minutes:
        return {}
    if manifest is None:
        raise invalid("Gói môn học này không hỗ trợ chia thời gian theo hoạt động.")
    if not lesson_type_id:
        raise invalid("Cần chọn loại tiết trước khi chia thời gian hoạt động.")
    lesson_type = find_lesson_type(manifest, lesson_type_id)
    if lesson_type is None:
        raise invalid("Không tìm thấy loại tiết này trong gói môn học.")

    valid_ids = {a.id for a in lesson_type.activities}
    if unknown := sorted(set(activity_minutes) - valid_ids):
        raise invalid(f"Hoạt động không thuộc loại tiết đã chọn: {', '.join(unknown)}.")

    cleaned: dict[str, int] = {}
    for key, value in activity_minutes.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise invalid("Số phút của từng hoạt động phải là số nguyên không âm.")
        cleaned[key] = value

    if sum(cleaned.values()) != duration_minutes:
        raise invalid(
            f"Tổng số phút các hoạt động phải bằng thời lượng tiết ({duration_minutes} phút)."
        )
    return cleaned


def _check_pack_options(
    manifest: SubjectManifest | None,
    lesson_type_id: str,
    pack_options: Mapping[str, Any],
) -> dict[str, Any]:
    if not pack_options:
        return {}
    if manifest is None:
        raise invalid("Gói môn học này không có tùy chọn riêng.")

    allowed = {o.id: o for o in manifest.options_for(lesson_type_id)}
    all_ids = {o.id for o in manifest.options}
    cleaned: dict[str, Any] = {}
    for key, value in pack_options.items():
        if key not in allowed:
            if key in all_ids:
                raise invalid(f"Tùy chọn '{key}' không áp dụng cho loại tiết đã chọn.")
            raise invalid(f"Không có tùy chọn '{key}' trong gói môn học này.")
        option = allowed[key]
        if not option.accepts(value):
            raise invalid(f"Giá trị không hợp lệ cho tùy chọn '{option.label}'.")
        cleaned[key] = value
    return cleaned


def validate_new_choices(
    manifest: SubjectManifest | None,
    *,
    lesson_type_id: str,
    activity_minutes: Mapping[str, Any],
    pack_options: Mapping[str, Any],
    duration_minutes: int,
) -> tuple[str, dict[str, int], dict[str, Any]]:
    """Kiểm tra lựa chọn khi tạo bài mới."""
    _check_lesson_type(manifest, lesson_type_id)
    cleaned_minutes = _check_activity_minutes(
        manifest, lesson_type_id, activity_minutes, duration_minutes
    )
    cleaned_options = _check_pack_options(manifest, lesson_type_id, pack_options)
    return lesson_type_id, cleaned_minutes, cleaned_options


def _rescale_minutes(existing: Mapping[str, int], duration_minutes: int) -> dict[str, int]:
    """Chia lại số phút theo tỷ lệ cũ khi đổi thời lượng tiết."""
    if not existing:
        return {}
    keys = list(existing.keys())
    weights = [float(existing[k]) for k in keys]
    scaled = apportion(weights, duration_minutes, low=0, high=duration_minutes)
    return dict(zip(keys, scaled, strict=True))


def _filter_options(
    manifest: SubjectManifest | None,
    lesson_type_id: str,
    existing: Mapping[str, Any],
) -> dict[str, Any]:
    """Bỏ các tùy chọn không còn hợp với loại tiết mới."""
    if not existing or manifest is None:
        return {}
    allowed = {o.id: o for o in manifest.options_for(lesson_type_id)}
    return {
        key: value
        for key, value in existing.items()
        if key in allowed and allowed[key].accepts(value)
    }


def apply_choice_changes(
    lecture: Lecture,
    changes: dict[str, Any],
    manifest: SubjectManifest | None,
) -> None:
    """Kiểm tra và làm sạch lựa chọn khi sửa bài, cập nhật thẳng vào `changes`.

    Chỉ kiểm tra phần liên quan tới trường được gửi. Gói đã bị rút thì sửa trường khác vẫn giữ
    nguyên dữ liệu cũ.
    """
    subject_changed = (
        "subject_pack" in changes and changes["subject_pack"] != lecture.subject_pack
    )
    lesson_type_sent = "lesson_type_id" in changes
    minutes_sent = "activity_minutes" in changes
    options_sent = "pack_options" in changes
    duration_changed = (
        "duration_minutes" in changes and changes["duration_minutes"] != lecture.duration_minutes
    )

    if not (
        subject_changed or lesson_type_sent or minutes_sent or options_sent or duration_changed
    ):
        return

    duration = changes.get("duration_minutes", lecture.duration_minutes)

    if subject_changed:
        # Đổi môn: xóa loại tiết, số phút, tùy chọn nếu không gửi kèm; sức học giữ nguyên.
        lesson_type_id = changes.get("lesson_type_id", "")
        activity_minutes = changes.get("activity_minutes", {})
        pack_options = changes.get("pack_options", {})
        lt, mins, opts = validate_new_choices(
            manifest,
            lesson_type_id=lesson_type_id,
            activity_minutes=activity_minutes,
            pack_options=pack_options,
            duration_minutes=duration,
        )
        changes["lesson_type_id"] = lt
        changes["activity_minutes"] = mins
        changes["pack_options"] = opts
        return

    lesson_type_id = changes.get("lesson_type_id", lecture.lesson_type_id)
    lesson_type_changed = lesson_type_sent and lesson_type_id != lecture.lesson_type_id

    if lesson_type_sent:
        _check_lesson_type(manifest, lesson_type_id)

    if minutes_sent:
        changes["activity_minutes"] = _check_activity_minutes(
            manifest, lesson_type_id, changes["activity_minutes"], duration
        )
    elif lesson_type_changed:
        changes["activity_minutes"] = {}
    elif duration_changed and lecture.activity_minutes:
        changes["activity_minutes"] = _rescale_minutes(lecture.activity_minutes, duration)

    if options_sent:
        changes["pack_options"] = _check_pack_options(
            manifest, lesson_type_id, changes["pack_options"]
        )
    elif lesson_type_changed:
        changes["pack_options"] = _filter_options(
            manifest, lesson_type_id, lecture.pack_options or {}
        )
