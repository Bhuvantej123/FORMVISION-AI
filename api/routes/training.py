"""Workout logging and history, progress summaries and progression suggestions."""

from __future__ import annotations

from datetime import date

from flask import Blueprint

from formvision.trainer.library import all_exercises
from formvision.trainer.models import Recommendation, StoredAnalysis, StoredWorkout, WorkoutLog
from formvision.trainer.planner import generate_plan, require_safety_acceptance
from formvision.trainer.progress import ProgressSummary, summarise
from formvision.trainer.progression import recommendations

from ..docs import Page, route
from ..errors import ApiError, not_found
from ..schemas import AcceptProgression, CreatedId, PageQuery, PlanOut, WorkoutCreate
from .deps import plan_or_404, profile_or_404, store

bp = Blueprint("training", __name__)


@route(bp, "/profiles/<int:profile_id>/workouts", "POST", summary="Log a completed workout", tag="History", response=StoredWorkout, status=201, body=WorkoutCreate, errors=(400, 404))
def log_workout(profile_id: int, body: WorkoutCreate) -> StoredWorkout:
    profile_or_404(profile_id)
    problems = []
    if body.performed_on > date.today():
        problems.append({"field": "performed_on", "message": "A workout cannot be logged for a future date."})
    library = all_exercises()
    for index, entry in enumerate(body.entries):
        if entry.exercise_id not in library:
            problems.append({"field": f"entries.{index}.exercise_id", "message": "Unknown exercise."})
        if entry.target_low > entry.target_high:
            problems.append({"field": f"entries.{index}.target_low", "message": "The target's low end cannot be above its high end."})
    if problems:
        raise ApiError(422, "validation_error", "Some of the information sent is not valid.", problems)
    workout_id = store().log_workout(profile_id, WorkoutLog(**body.model_dump()))
    return StoredWorkout(id=workout_id, **body.model_dump())


@route(bp, "/profiles/<int:profile_id>/workouts", summary="Workout history, newest first", tag="History", response=StoredWorkout, paged=True, query=PageQuery, errors=(404,))
def list_workouts(profile_id: int, query: PageQuery) -> Page:
    profile_or_404(profile_id)
    workouts = list(reversed(store().workouts(profile_id)))
    return Page(items=workouts[query.offset:query.offset + query.limit], total=len(workouts), limit=query.limit, offset=query.offset)


@route(bp, "/profiles/<int:profile_id>/workouts/<int:workout_id>", "DELETE", summary="Remove a logged workout, to correct a mistake", tag="History", status=204, errors=(404,))
def delete_workout(profile_id: int, workout_id: int) -> None:
    profile_or_404(profile_id)
    if not store().delete_workout(profile_id, workout_id):
        raise not_found("workout")


@route(bp, "/profiles/<int:profile_id>/progress", summary="Progress calculated only from logged workouts and saved analyses", tag="Progress", response=ProgressSummary, errors=(404,))
def progress(profile_id: int) -> ProgressSummary:
    profile_or_404(profile_id)
    return summarise(store().workouts(profile_id), store().analyses(profile_id), store().latest_plan(profile_id), date.today())


@route(bp, "/profiles/<int:profile_id>/progression", summary="Suggestions for each exercise in the current plan", tag="Progress", response=list[Recommendation], errors=(404,))
def progression(profile_id: int) -> list[Recommendation]:
    profile = profile_or_404(profile_id)
    return recommendations(profile, plan_or_404(profile_id), store().workouts(profile_id), store().analyses(profile_id))


@route(bp, "/profiles/<int:profile_id>/progression/accept", "POST", summary="Accept a current suggestion and rebuild the plan. Only suggestions the rules made right now can be accepted", tag="Progress", response=PlanOut, body=AcceptProgression, errors=(400, 403, 404, 409))
def accept_progression(profile_id: int, body: AcceptProgression) -> PlanOut:
    profile = profile_or_404(profile_id)
    require_safety_acceptance(profile)
    current = recommendations(profile, plan_or_404(profile_id), store().workouts(profile_id), store().analyses(profile_id))
    match = next((r for r in current if r.exercise_id == body.exercise_id and r.next_exercise_id == body.next_exercise_id), None)
    if match is None:
        raise ApiError(409, "not_recommended", "That change is not currently suggested for this exercise, so it cannot be applied.")
    store().set_override(profile_id, match.pattern, match.next_exercise_id)
    plan = generate_plan(profile, store().overrides(profile_id))
    store().save_plan(profile_id, plan)
    return PlanOut(plan=plan, up_to_date=True)


@route(bp, "/profiles/<int:profile_id>/analyses", summary="Saved analysis history, newest first", tag="History", response=StoredAnalysis, paged=True, query=PageQuery, errors=(404,))
def list_analyses(profile_id: int, query: PageQuery) -> Page:
    profile_or_404(profile_id)
    analyses = list(reversed(store().analyses(profile_id)))
    return Page(items=analyses[query.offset:query.offset + query.limit], total=len(analyses), limit=query.limit, offset=query.offset)
