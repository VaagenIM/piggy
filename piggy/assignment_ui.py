from __future__ import annotations

from typing import Any, Mapping
from urllib.parse import urlsplit

ASSIGNMENT_UI_LABELS: dict[str, dict[str, str]] = {
    "": {
        "overview": "Oversikt for denne delen",
        "goal": "Mål",
        "deliverables": "Dette leverer du",
        "done_when": "Ferdig når",
        "start_here": "Start her",
        "steps_nav": "Steg i oppdraget",
        "pagination_nav": "Forrige og neste del i oppdraget",
        "previous": "Forrige",
        "next": "Neste",
        "progress_label": "Framdrift på denne siden",
        "progress_local_note": "Lagres bare i denne nettleseren",
        "progress_reset": "Nullstill",
        "mark_done": "Merk delen som ferdig",
        "marked_done": "Ferdig",
        "parts_done_suffix": "ferdig",
        "of_word": "av",
    },
    "nno": {
        "overview": "Oversikt for denne delen",
        "goal": "Mål",
        "deliverables": "Dette leverer du",
        "done_when": "Ferdig når",
        "start_here": "Start her",
        "steps_nav": "Steg i oppdraget",
        "pagination_nav": "Førre og neste del i oppdraget",
        "previous": "Førre",
        "next": "Neste",
        "progress_label": "Framdrift på denne sida",
        "progress_local_note": "Vert berre lagra i denne nettlesaren",
        "progress_reset": "Nullstill",
        "mark_done": "Merk delen som ferdig",
        "marked_done": "Ferdig",
        "parts_done_suffix": "ferdig",
        "of_word": "av",
    },
    "eng": {
        "overview": "Overview for this part",
        "goal": "Goal",
        "deliverables": "Deliverables",
        "done_when": "Done when",
        "start_here": "Start here",
        "steps_nav": "Assignment steps",
        "pagination_nav": "Previous and next assignment part",
        "previous": "Previous",
        "next": "Next",
        "progress_label": "Progress on this page",
        "progress_local_note": "Saved only in this browser",
        "progress_reset": "Reset",
        "mark_done": "Mark this part as done",
        "marked_done": "Done",
        "parts_done_suffix": "done",
        "of_word": "of",
    },
    "ukr": {
        "overview": "Огляд цієї частини",
        "goal": "Мета",
        "deliverables": "Що здати",
        "done_when": "Готово, коли",
        "start_here": "Почати тут",
        "steps_nav": "Кроки завдання",
        "pagination_nav": "Попередня і наступна частина завдання",
        "previous": "Попередня",
        "next": "Наступна",
        "progress_label": "Прогрес на цій сторінці",
        "progress_local_note": "Зберігається лише в цьому браузері",
        "progress_reset": "Скинути",
        "mark_done": "Позначити частину як виконану",
        "marked_done": "Виконано",
        "parts_done_suffix": "виконано",
        "of_word": "з",
    },
}


def get_assignment_ui_labels(language: str = "") -> dict[str, str]:
    key = language if isinstance(language, str) else ""
    return ASSIGNMENT_UI_LABELS.get(key, ASSIGNMENT_UI_LABELS[""])


def _clean_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split()).strip()


def _clean_deliverables(value: Any) -> list[str]:
    if isinstance(value, str):
        text = _clean_text(value)
        return [text] if text else []
    if isinstance(value, (list, tuple)):
        items = [_clean_text(item) for item in value]
        return [item for item in items if item]
    return []


def _safe_start_href(raw_target: Any) -> str:
    target = _clean_text(raw_target)
    if not target:
        return ""
    if target.startswith("#") and len(target) > 1:
        return target
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or target.startswith("//"):
        return ""
    if target.startswith("/"):
        return target
    return ""


def _parse_start_here(value: Any, default_label: str) -> dict[str, str] | None:
    if isinstance(value, str):
        href = _safe_start_href(value)
        return {"label": default_label, "href": href} if href else None
    if isinstance(value, Mapping):
        href = _safe_start_href(value.get("target") or value.get("href"))
        if not href:
            return None
        label = _clean_text(value.get("label")) or default_label
        return {"label": label, "href": href}
    return None


def build_assignment_brief(meta: Mapping[str, Any] | None, language: str = "") -> dict[str, Any] | None:
    """Build structured header data for pages with page_type: assignment."""
    if not meta or meta.get("page_type") != "assignment":
        return None

    labels = get_assignment_ui_labels(language)
    goal = _clean_text(meta.get("goal"))
    deliverables = _clean_deliverables(meta.get("deliverables"))
    done_when = _clean_text(meta.get("done_when"))
    start_here = _parse_start_here(meta.get("start_here"), labels["start_here"])

    if not any((goal, deliverables, done_when, start_here)):
        return None

    return {
        "labels": labels,
        "goal": goal,
        "deliverables": deliverables,
        "done_when": done_when,
        "start_here": start_here,
    }


def _level_label(topic_meta: Mapping[str, Any]) -> str:
    custom = _clean_text(topic_meta.get("level_name"))
    if custom:
        return custom
    topic_type = topic_meta.get("type")
    if topic_type == "assignment":
        return "Oppgave"
    if topic_type == "information":
        return "Tema"
    return "Level"


def _level_title(assignment: Mapping[str, Any], language: str) -> str:
    translation_meta = assignment.get("translation_meta") or {}
    if language and language in translation_meta:
        meta = translation_meta[language]
    else:
        meta = assignment.get("meta") or {}
    return _clean_text(meta.get("title") or meta.get("name"))


def _level_url(topic_url: str, slug: str, assignment: Mapping[str, Any], language: str, github_pages: bool) -> str:
    base = f"{topic_url.rstrip('/')}/{slug}"
    translation_meta = assignment.get("translation_meta") or {}
    if github_pages and language and language in translation_meta:
        return f"{base}/lang/{language}"
    return base


def build_assignment_navigation(
    levels_data: Mapping[str, Any] | None,
    current_level: Any,
    topic_url: str,
    *,
    language: str = "",
    github_pages: bool = False,
    book_navigation: Any = None,
    page_type: Any = None,
) -> dict[str, Any] | None:
    """Build step-bar and prev/next navigation for multi-level assignments."""
    if book_navigation or not levels_data:
        return None

    topic_meta = levels_data.get("meta") or {}
    if topic_meta.get("sibling_links") is False:
        return None

    is_assignment = topic_meta.get("type") == "assignment" or page_type == "assignment"
    if not is_assignment:
        return None

    raw_items = levels_data.get("data") or {}
    if len(raw_items) < 2:
        return None

    try:
        current_num = int(current_level)
    except (TypeError, ValueError):
        return None

    numbered: list[tuple[int, str, Mapping[str, Any]]] = []
    for slug, assignment in raw_items.items():
        if not isinstance(assignment, Mapping) or "level" not in assignment:
            return None
        try:
            level_num = int(assignment["level"])
        except (TypeError, ValueError):
            return None
        numbered.append((level_num, slug, assignment))

    numbered.sort(key=lambda item: item[0])

    level_name = _level_label(topic_meta)
    labels = get_assignment_ui_labels(language)
    steps: list[dict[str, Any]] = []
    current_index: int | None = None

    for idx, (level_num, slug, assignment) in enumerate(numbered):
        is_current = level_num == current_num
        if is_current:
            current_index = idx
        title = _level_title(assignment, language) or f"{level_name} {level_num}"
        steps.append(
            {
                "number": level_num,
                "label": f"{level_name} {level_num}",
                "title": title,
                "url": _level_url(topic_url, slug, assignment, language, github_pages),
                "is_current": is_current,
            }
        )

    if current_index is None:
        return None

    previous_step = steps[current_index - 1] if current_index > 0 else None
    next_step = steps[current_index + 1] if current_index + 1 < len(steps) else None

    return {
        "level_name": level_name,
        "current_index": current_index,
        "total": len(steps),
        "steps": steps,
        "previous": previous_step,
        "next": next_step,
        "labels": labels,
    }
