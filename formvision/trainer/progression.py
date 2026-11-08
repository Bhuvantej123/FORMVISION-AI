"""Progression suggestions, based only on what the person logged and any saved form checks.

Order of precedence: pain, then too hard, then not enough data, then a failed form check, then
ready to progress. Suggestions are never applied automatically, and the safety filter still decides.
"""

from __future__ import annotations

from .library import all_exercises, load_plan_rules
from .models import Plan, PlanItem, Profile, Recommendation, StoredAnalysis, StoredWorkout, WorkoutEntry
from .planner import is_exercise_allowed

_PROGRESSABLE = {"squat", "hinge", "push", "pull", "lunge", "core", "balance", "cardio"}
_CONSULT = " If pain continues, stop and speak to a doctor or physiotherapist."


def required_streak(profile: Profile) -> int:
    rules = load_plan_rules()["progression_streak"]
    return rules.get(profile.age_group, rules["default"])


def _entries_for(exercise_id: str, workouts: list[StoredWorkout]) -> list[WorkoutEntry]:
    """Most recent first."""
    ordered = sorted(workouts, key=lambda w: (w.performed_on, w.id), reverse=True)
    return [entry for workout in ordered for entry in workout.entries if entry.exercise_id == exercise_id]


def _hit_top(entry: WorkoutEntry) -> bool:
    return len(entry.amounts) >= entry.target_sets and all(a >= entry.target_high for a in entry.amounts[:entry.target_sets])


def _missed_bottom(entry: WorkoutEntry) -> bool:
    return len(entry.amounts) < entry.target_sets or any(a < entry.target_low for a in entry.amounts)


def _flagged_form_checks(exercise_id: str, analyses: list[StoredAnalysis]) -> list[str]:
    """Checks flagged in the newest usable analysis of this exercise, if there is one."""
    form_check = all_exercises()[exercise_id].form_check
    if form_check is None:
        return []
    usable = sorted((a for a in analyses if a.exercise == form_check and a.status == "ok"), key=lambda a: (a.created_on, a.id))
    if not usable:
        return []
    return [check for check, status in usable[-1].checks.items() if status == "possible_issue"]


def _next_variation(item: PlanItem, profile: Profile) -> str | None:
    """The gentlest harder variation this person is allowed. Equipment and safety rules still apply."""
    library = all_exercises()
    current = library[item.exercise_id]
    harder = [
        e for e in library.values()
        if e.pattern == current.pattern and e.difficulty > current.difficulty and is_exercise_allowed(e, profile)
    ]
    if not harder:
        return None
    return min(harder, key=lambda e: (e.difficulty, e.id)).id


def _easier_variation(item: PlanItem, profile: Profile) -> str | None:
    library = all_exercises()
    current = library[item.exercise_id]
    easier = [
        e for e in library.values()
        if e.pattern == current.pattern and e.difficulty < current.difficulty and is_exercise_allowed(e, profile)
    ]
    if not easier:
        return None
    return max(easier, key=lambda e: (e.difficulty, e.id)).id


def recommend_for_item(item: PlanItem, profile: Profile, workouts: list[StoredWorkout], analyses: list[StoredAnalysis]) -> Recommendation:
    library = all_exercises()
    streak = required_streak(profile)
    entries = _entries_for(item.exercise_id, workouts)
    used = min(len(entries), streak)

    def result(action: str, message: str, next_id: str | None = None, consult: bool = False) -> Recommendation:
        return Recommendation(
            pattern=item.pattern, exercise_id=item.exercise_id, exercise_name=item.name, action=action, message=message,
            next_exercise_id=next_id, next_exercise_name=library[next_id].name if next_id else None,
            sessions_used=used, consult_doctor=consult,
        )

    if entries and entries[0].pain:
        easier = _easier_variation(item, profile)
        if easier:
            return result("step_back", f"You reported pain last time. Try {library[easier].name} instead." + _CONSULT, easier, True)
        return result("hold", "You reported pain last time, and this is already the easiest option. Rest this exercise for now." + _CONSULT, consult=True)

    if len(entries) >= 2 and all(e.effort == "hard" and _missed_bottom(e) for e in entries[:2]):
        easier = _easier_variation(item, profile)
        if easier:
            return result("step_back", f"The last two sessions felt hard and fell short of the target. Building up from {library[easier].name} may help.", easier)
        return result("hold", "The last two sessions felt hard and fell short of the target. Stay here and do fewer reps until it feels steadier.")

    if len(entries) < streak:
        return result("not_enough_data", f"Log this exercise {streak - len(entries)} more time(s) before a suggestion can be made.")

    flagged = _flagged_form_checks(item.exercise_id, analyses)
    if flagged:
        return result("hold", "Your latest form check found a possible issue. Work on that before making this harder, then check again.")

    recent = entries[:streak]
    if not all(_hit_top(e) and e.effort != "hard" for e in recent):
        return result("hold", f"Keep going. Move on once you reach {item.high} {item.unit} on every set for {streak} sessions in a row, without it feeling hard.")

    next_id = _next_variation(item, profile)
    if next_id:
        return result("progress_variation", f"You hit the top of your target for {streak} sessions in a row. You could try {library[next_id].name}.", next_id)
    return result("increase_target", f"You hit the top of your target for {streak} sessions in a row. This is the hardest option suited to your profile, so add a little more {item.unit} if it still feels comfortable.")


def recommendations(profile: Profile, plan: Plan, workouts: list[StoredWorkout], analyses: list[StoredAnalysis]) -> list[Recommendation]:
    """One suggestion per distinct exercise in the plan. Stretches are not progressed."""
    seen: dict[str, PlanItem] = {}
    for session in plan.sessions:
        for item in session.items:
            if item.pattern in _PROGRESSABLE:
                seen.setdefault(item.exercise_id, item)
    return [recommend_for_item(item, profile, workouts, analyses) for item in seen.values()]
