"""Exercise library and warm-up and cool-down routines. Read-only."""

from __future__ import annotations

from flask import Blueprint

from formvision.trainer.library import all_exercises, all_routines
from formvision.trainer.models import Routine
from formvision.trainer.planner import is_exercise_allowed

from ..docs import route
from ..errors import not_found
from ..schemas import ExerciseOut, ExerciseQuery
from .deps import profile_or_404

bp = Blueprint("library", __name__)


@route(bp, "/exercises", summary="List exercises. With profile_id, marks which suit that person", tag="Library", response=list[ExerciseOut], query=ExerciseQuery, errors=(404,))
def list_exercises(query: ExerciseQuery) -> list[ExerciseOut]:
    profile = profile_or_404(query.profile_id) if query.profile_id is not None else None
    results = []
    for exercise in all_exercises().values():
        if query.category and exercise.category != query.category:
            continue
        if query.pattern and exercise.pattern != query.pattern:
            continue
        if query.form_check is not None and (exercise.form_check is not None) != query.form_check:
            continue
        suitable = is_exercise_allowed(exercise, profile) if profile else None
        results.append(ExerciseOut(**exercise.model_dump(), suitable=suitable))
    return results


@route(bp, "/exercises/<exercise_id>", summary="Full instructions for one exercise", tag="Library", response=ExerciseOut, errors=(404,))
def get_exercise(exercise_id: str) -> ExerciseOut:
    exercise = all_exercises().get(exercise_id)
    if exercise is None:
        raise not_found("exercise")
    return ExerciseOut(**exercise.model_dump())


@route(bp, "/routines", summary="Warm-up and cool-down routines", tag="Library", response=list[Routine])
def list_routines() -> list[Routine]:
    return list(all_routines().values())
