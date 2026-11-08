"""Progress summaries. Every number here is computed from logged workouts and saved analyses.

Nothing is estimated or filled in. With no data, the summary is empty and says so.
"""

from __future__ import annotations

from datetime import date, timedelta

from pydantic import BaseModel

from .library import all_exercises
from .models import Plan, StoredAnalysis, StoredWorkout

_WEEKS_SHOWN = 8


class WeekCount(BaseModel):
    week_start: date
    workouts: int


class ExercisePoint(BaseModel):
    day: date
    best_set: float
    total: float
    effort: str
    pain: bool


class ExerciseTrend(BaseModel):
    exercise_id: str
    name: str
    unit: str
    sessions: int
    best_set: float
    points: list[ExercisePoint]


class FormPoint(BaseModel):
    day: date
    checks_assessed: int
    checks_good: int
    checks_borderline: int
    checks_flagged: int
    rep_count: int | None = None
    hold_seconds: float | None = None
    good_form_seconds: float | None = None
    mean_rom_deg: float | None = None


class FormTrend(BaseModel):
    """Only analyses of the same exercise from the same camera view are comparable."""

    exercise: str
    view: str
    media_type: str
    points: list[FormPoint]


class ProgressSummary(BaseModel):
    has_data: bool
    total_workouts: int
    workouts_last_7_days: int
    planned_days_per_week: int | None = None
    weeks: list[WeekCount]
    exercises: list[ExerciseTrend]
    form: list[FormTrend]
    analyses_not_assessed: int


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def summarise(workouts: list[StoredWorkout], analyses: list[StoredAnalysis], plan: Plan | None, today: date) -> ProgressSummary:
    workouts = sorted(workouts, key=lambda w: (w.performed_on, w.id))
    this_week = _week_start(today)
    week_starts = [this_week - timedelta(weeks=i) for i in range(_WEEKS_SHOWN - 1, -1, -1)]
    weeks = [WeekCount(week_start=s, workouts=sum(1 for w in workouts if _week_start(w.performed_on) == s)) for s in week_starts]

    grouped: dict[str, list[ExercisePoint]] = {}
    units: dict[str, str] = {}
    for workout in workouts:
        for entry in workout.entries:
            units[entry.exercise_id] = entry.unit
            grouped.setdefault(entry.exercise_id, []).append(ExercisePoint(
                day=workout.performed_on, best_set=max(entry.amounts), total=sum(entry.amounts),
                effort=entry.effort, pain=entry.pain,
            ))
    library = all_exercises()
    exercises = [
        ExerciseTrend(
            exercise_id=exercise_id,
            name=library[exercise_id].name if exercise_id in library else exercise_id,
            unit=units[exercise_id], sessions=len(points), best_set=max(p.best_set for p in points), points=points,
        )
        for exercise_id, points in sorted(grouped.items())
    ]

    assessed = [a for a in analyses if a.status == "ok"]
    form_groups: dict[tuple[str, str, str], list[FormPoint]] = {}
    for analysis in sorted(assessed, key=lambda a: (a.created_on, a.id)):
        statuses = list(analysis.checks.values())
        form_groups.setdefault((analysis.exercise, analysis.view, analysis.media_type), []).append(FormPoint(
            day=analysis.created_on,
            checks_assessed=sum(s != "could_not_assess" for s in statuses),
            checks_good=statuses.count("good"),
            checks_borderline=statuses.count("borderline"),
            checks_flagged=statuses.count("possible_issue"),
            rep_count=analysis.rep_count,
            hold_seconds=analysis.hold_seconds,
            good_form_seconds=analysis.good_form_seconds,
            mean_rom_deg=analysis.mean_rom_deg,
        ))
    form = [FormTrend(exercise=e, view=v, media_type=m, points=p) for (e, v, m), p in sorted(form_groups.items())]

    return ProgressSummary(
        has_data=bool(workouts or analyses),
        total_workouts=len(workouts),
        workouts_last_7_days=sum(1 for w in workouts if today - timedelta(days=6) <= w.performed_on <= today),
        planned_days_per_week=len(plan.sessions) if plan else None,
        weeks=weeks,
        exercises=exercises,
        form=form,
        analyses_not_assessed=len(analyses) - len(assessed),
    )
