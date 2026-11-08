"""Exercise registry. To add an exercise: write a spec module, a rules file, and list it here."""

from __future__ import annotations

from .base import ExerciseSpec
from .lunge import LungeSpec
from .plank import PlankSpec
from .pushup import PushUpSpec
from .squat import SquatSpec

_REGISTRY: dict[str, ExerciseSpec] = {spec.id: spec for spec in (SquatSpec(), PushUpSpec(), PlankSpec(), LungeSpec())}


def get_exercise(exercise_id: str) -> ExerciseSpec:
    try:
        return _REGISTRY[exercise_id]
    except KeyError:
        raise ValueError(f"Form analysis is not available for '{exercise_id}'.") from None


def supported_exercises() -> list[ExerciseSpec]:
    return list(_REGISTRY.values())
