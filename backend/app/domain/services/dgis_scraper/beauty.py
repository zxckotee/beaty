"""Beauty-related rubric heuristics."""

from __future__ import annotations

_KEYWORDS = (
    "салон",
    "красот",
    "парикмах",
    "маникюр",
    "педикюр",
    "барбер",
    "косметолог",
    "спа",
    "эпиля",
    "ресниц",
    "бров",
    "стилист",
    "наращив",
    "массаж",
    "тату",
    "перманент",
    "ногт",
)


def is_beauty_related(rubrics: list[str], name: str) -> bool:
    blob = " ".join(rubrics).lower() + " " + (name or "").lower()
    return any(kw in blob for kw in _KEYWORDS)