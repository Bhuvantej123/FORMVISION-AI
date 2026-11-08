"""Load and validate curated content. Bad content fails loudly at startup, not during a workout."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .models import Exercise, Routine

CONTENT_DIR = Path(__file__).resolve().parents[2] / "content"
_ENGINE_EXERCISES = {"squat", "pushup", "plank", "lunge"}


class ContentError(ValueError):
    pass


@lru_cache
def load_plan_rules() -> dict[str, Any]:
    with open(CONTENT_DIR / "plan_rules.json", encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache
def _load() -> tuple[dict[str, Exercise], dict[str, Routine]]:
    with open(CONTENT_DIR / "exercises.json", encoding="utf-8") as handle:
        raw = json.load(handle)
    exercises = {item["id"]: Exercise(**item) for item in raw["exercises"]}
    routines = {item["id"]: Routine(**item) for item in raw["routines"]}
    if len(exercises) != len(raw["exercises"]):
        raise ContentError("Exercise ids must be unique.")
    for exercise in exercises.values():
        _check_links(exercise, exercises)
        if exercise.form_check is not None and exercise.form_check not in _ENGINE_EXERCISES:
            raise ContentError(f"{exercise.id}: no engine exercise named {exercise.form_check}.")
    return exercises, routines


def _check_links(exercise: Exercise, exercises: dict[str, Exercise]) -> None:
    for field, must_compare in (("easier", lambda other: other.difficulty <= exercise.difficulty), ("harder", lambda other: other.difficulty >= exercise.difficulty)):
        target_id = getattr(exercise, field)
        if target_id is None:
            continue
        other = exercises.get(target_id)
        if other is None:
            raise ContentError(f"{exercise.id}: {field} points to unknown exercise {target_id}.")
        if other.pattern != exercise.pattern:
            raise ContentError(f"{exercise.id}: {field} must be the same movement type.")
        if not must_compare(other):
            raise ContentError(f"{exercise.id}: {field} has the wrong difficulty order.")


def all_exercises() -> dict[str, Exercise]:
    return _load()[0]


def get_exercise(exercise_id: str) -> Exercise:
    return all_exercises()[exercise_id]


def all_routines() -> dict[str, Routine]:
    return _load()[1]
