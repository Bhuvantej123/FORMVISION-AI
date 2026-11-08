"""Rule-based plan generation. The same profile always produces the same plan.

Safety filtering happens first and cannot be overridden: not by goals, and not by accepted
progressions. Anything left unfilled is reported rather than quietly replaced with something unsafe.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..schemas import DISCLAIMER
from .library import all_exercises, all_routines, load_plan_rules
from .models import Exercise, GuidelineCheck, Pattern, Plan, PlanItem, Profile, Routine, Session

DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_EQUIPMENT_ORDER = {"none": 0, "home": 1, "gym": 2}
_REP_SECONDS = 4  # Rough time for one controlled rep, used only to fit sessions to available time
_TRANSITION_S = 15
_SHORT_SESSION_MINUTES = 20
_PATTERN_LABELS = {
    "squat": "squat", "hinge": "hip hinge", "push": "pushing", "pull": "pulling", "lunge": "lunge",
    "core": "core", "cardio": "cardio", "balance": "balance", "mobility": "mobility",
}
_GOAL_LABELS = {
    "general_fitness": "general fitness", "strength": "strength", "weight_management": "weight management",
    "flexibility": "flexibility", "mobility": "mobility",
}
# Strength days are spread so full-body sessions never fall on consecutive days.
_FULL_BODY_DAYS = {1: (0,), 2: (0, 3), 3: (0, 2, 4)}
_SPLIT_DAYS = {4: (0, 1, 3, 4), 5: (0, 1, 2, 4, 5)}
_EXTRA_DAY_ORDER = (5, 1, 3, 6, 2, 4, 0)


class PlanRefused(ValueError):
    """A plan must not be generated yet. The message says what is needed."""


def difficulty_cap(profile: Profile) -> int:
    return load_plan_rules()["difficulty_caps"][profile.age_group][profile.level]


def _allowed_impact(profile: Profile) -> list[str]:
    rules = load_plan_rules()["allowed_impact"]
    return rules["senior"] if profile.age_group == "senior" else rules[profile.level]


def is_exercise_allowed(exercise: Exercise, profile: Profile, *, ignore_limitations: bool = False) -> bool:
    """The hard safety filter. Every exercise in any plan must pass this."""
    if profile.age_group in exercise.not_for_ages:
        return False
    if _EQUIPMENT_ORDER[exercise.equipment] > _EQUIPMENT_ORDER[profile.equipment]:
        return False
    if exercise.impact not in _allowed_impact(profile):
        return False
    if not ignore_limitations and set(exercise.avoid_if) & set(profile.limitations):
        return False
    return True


def _pick(pattern: Pattern, profile: Profile, overrides: dict[str, str], used: set[str], offset: int, kind: str = "movement") -> tuple[Exercise | None, str]:
    """Choose an exercise for a movement type, returning it with the reason it was chosen."""
    exercises = all_exercises()
    cap = difficulty_cap(profile)
    allowed = sorted(
        (
            e for e in exercises.values()
            if e.pattern == pattern and e.id not in used and is_exercise_allowed(e, profile)
            # Tired legs land badly, so jumping never follows strength work in the same session.
            and not (e.pattern == "cardio" and e.impact == "high" and kind != "movement")
        ),
        key=lambda e: (e.difficulty, e.id),
    )
    if not allowed:
        return None, ""

    if pattern == "mobility":  # Rotate stretches across the week for variety.
        return allowed[offset % len(allowed)], "Keeps your joints moving comfortably."

    override = exercises.get(overrides.get(pattern, ""))
    if override is not None and override in allowed:
        return override, "You accepted this as your next step."

    within_cap = [e for e in allowed if e.difficulty <= cap]
    if not within_cap:
        return None, ""
    chosen = within_cap[-1]
    if profile.goal == "strength":  # Someone training for strength with weights available should use them.
        loaded = [e for e in within_cap if e.load == "external"]
        if loaded:
            chosen = loaded[-1]

    reason = f"Suits your {profile.level} level."
    unrestricted = [
        e for e in exercises.values()
        if e.pattern == pattern and e.difficulty <= cap and e.id not in used and is_exercise_allowed(e, profile, ignore_limitations=True)
    ]
    if unrestricted and max(e.difficulty for e in unrestricted) > chosen.difficulty:
        reason += " A harder option was left out because of a limitation you told us about."
    return chosen, reason


def _prescribe(exercise: Exercise, profile: Profile, budget_s: int) -> dict | None:
    """Sets, range and rest for this person. Returns None if it cannot fit the time left."""
    rules = load_plan_rules()
    age = profile.age_group
    if exercise.dose == "time":
        table = rules["cardio_seconds"]["senior" if age == "senior" else profile.level]
        if exercise.impact == "high":  # Jumping is done in short bursts, never for ten minutes straight.
            table = rules["high_impact_cardio_seconds"]
        high = min(table["high"], budget_s)
        if high < 120:
            return None
        return {"sets": 1, "low": min(table["low"], high), "high": high, "unit": "seconds", "rest_s": 0}

    if exercise.category == "flexibility":
        # Stretches and mobility drills stay gentle whatever the goal or level.
        if exercise.dose == "hold":
            return {**rules["stretch"], "unit": "seconds"}
        return {**rules["mobility_reps"], "unit": "reps"}
    if exercise.category == "balance":
        return {**rules["balance"], "unit": "seconds"}
    if exercise.dose == "hold":
        return {**rules["hold_table"]["senior" if age == "senior" else profile.level], "unit": "seconds"}

    row = dict(rules["rep_tables"][profile.goal][profile.level])
    limits = rules["age_rep_limits"].get(age)
    if limits:
        row["sets"] = min(row["sets"], limits["max_sets"])
        row["low"], row["high"] = limits["low"], limits["high"]
        row["rest_s"] = max(row["rest_s"], limits["min_rest_s"])
    return {**row, "unit": "reps"}


def _estimate(prescription: dict, per_side: bool) -> int:
    side_factor = 2 if per_side else 1
    if prescription["unit"] == "seconds" and prescription["sets"] == 1:
        return prescription["high"] + _TRANSITION_S
    work = prescription["high"] * (1 if prescription["unit"] == "seconds" else _REP_SECONDS) * side_factor
    return prescription["sets"] * work + (prescription["sets"] - 1) * prescription["rest_s"] + _TRANSITION_S


def _effort_text(profile: Profile) -> str:
    effort = load_plan_rules()["effort"]
    return effort.get(profile.age_group) or effort[profile.level]


def _load_text(exercise: Exercise, profile: Profile) -> str | None:
    if exercise.load != "external":
        return None
    guidance = load_plan_rules()["load_guidance"]
    return guidance.get(profile.age_group) or guidance["default"]


def _routine(kind: str, profile: Profile) -> Routine:
    routines = all_routines()
    if profile.age_group == "senior":
        return routines[f"{kind}_gentle"]
    return routines[f"{kind}_short" if profile.minutes_per_session <= _SHORT_SESSION_MINUTES else f"{kind}_standard"]


def _patterns_for(kind: str, profile: Profile) -> list[str]:
    rules = load_plan_rules()["session_patterns"]
    if kind == "full_body":
        patterns = list(rules["full_body"][profile.goal])
    elif kind == "movement":
        patterns = list(rules["movement"].get(profile.goal, rules["movement"]["default"]))
    else:
        patterns = list(rules[kind])
    if profile.age_group == "senior":  # Falls prevention: balance comes first for older adults.
        patterns = ["balance"] + [p for p in patterns if p != "balance"]
    return patterns


@dataclass
class _Slot:
    exercise: Exercise
    reason: str
    dose: dict
    target_sets: int
    target_high: int
    sets: int = 1

    @property
    def seconds(self) -> int:
        return _estimate({**self.dose, "sets": self.sets}, self.exercise.per_side)


def _choose_exercises(kind: str, profile: Profile, overrides: dict[str, str], unfilled: set[str], day: int, budget: int) -> list[_Slot]:
    """Take exercises in priority order, one set each, for as long as they fit the time."""
    slots: list[_Slot] = []
    used: set[str] = set()
    for offset, pattern in enumerate(_patterns_for(kind, profile)):
        exercise, reason = _pick(pattern, profile, overrides, used, day + offset, kind)
        if exercise is None:
            # A second helping of a movement type (upper and lower days) is optional, not a gap.
            if pattern not in {s.exercise.pattern for s in slots}:
                unfilled.add(pattern)
            continue
        dose = _prescribe(exercise, profile, budget)
        if dose is None:
            continue
        target_high = dose["high"]
        if exercise.dose == "time":  # Start at the short end. Spare time extends it later.
            dose["high"] = dose["low"]
        slot = _Slot(exercise, reason, dose, target_sets=dose["sets"], target_high=target_high)
        if slot.seconds > budget:
            continue
        budget -= slot.seconds
        used.add(exercise.id)
        slots.append(slot)
    return slots


def _share_time(slots: list[_Slot], budget: int) -> int:
    """Hand out remaining time one set at a time, so no exercise is starved. Returns time left."""
    growing = True
    while growing:
        growing = False
        for slot in slots:
            if slot.sets < slot.target_sets:
                before = slot.seconds
                slot.sets += 1
                if slot.seconds - before > budget:
                    slot.sets -= 1
                else:
                    budget -= slot.seconds - before
                    growing = True
    for slot in slots:  # Then let any cardio run longer, up to its target.
        if slot.exercise.dose == "time":
            extra = min(budget, slot.target_high - slot.dose["high"])
            slot.dose["high"] += extra
            budget -= extra
    return budget


def _build_session(day: int, kind: str, profile: Profile, overrides: dict[str, str], unfilled: set[str]) -> Session:
    warm_up, cool_down = _routine("warm_up", profile), _routine("cool_down", profile)
    budget = profile.minutes_per_session * 60 - warm_up.seconds - cool_down.seconds
    chosen = _choose_exercises(kind, profile, overrides, unfilled, day, budget)
    budget = _share_time(chosen, budget)

    items = [
        PlanItem(
            exercise_id=slot.exercise.id, name=slot.exercise.name, pattern=slot.exercise.pattern, sets=slot.sets,
            low=slot.dose["low"], high=slot.dose["high"], unit=slot.dose["unit"], per_side=slot.exercise.per_side,
            rest_s=slot.dose["rest_s"], effort=_effort_text(profile) if slot.dose["unit"] == "reps" else "",
            load_guidance=_load_text(slot.exercise, profile),
            reason=f"{_PATTERN_LABELS[slot.exercise.pattern].capitalize()} work for your {_GOAL_LABELS[profile.goal]} goal. {slot.reason}",
            form_check=slot.exercise.form_check, estimated_s=slot.seconds,
        )
        for slot in chosen
    ]
    used_seconds = profile.minutes_per_session * 60 - budget
    return Session(
        day=day, day_name=DAY_NAMES[day], kind=kind, warm_up=warm_up, items=items, cool_down=cool_down,
        estimated_minutes=round(used_seconds / 60, 1),
    )


def _weekly_layout(profile: Profile) -> list[tuple[int, str]]:
    """Which weekday gets which session. Strength days are limited by age, level and goal."""
    rules = load_plan_rules()
    limits = rules["max_strength_days"]
    limit = limits[profile.level]
    if profile.age_group in limits:
        limit = min(limit, limits[profile.age_group])
    strength_days = min(profile.days_per_week, limit, rules["strength_days_by_goal"][profile.goal])

    if strength_days >= 4:
        days = _SPLIT_DAYS[strength_days]
        layout = [(day, "upper" if i % 2 == 0 else "lower") for i, day in enumerate(days)]
    else:
        layout = [(day, "full_body") for day in _FULL_BODY_DAYS[strength_days]]
    taken = {day for day, _ in layout}
    extras = [day for day in _EXTRA_DAY_ORDER if day not in taken][: profile.days_per_week - strength_days]
    layout += [(day, "movement") for day in extras]
    return sorted(layout)


def _notices(profile: Profile) -> list[str]:
    notices = [DISCLAIMER]
    if profile.age_group == "teen":
        notices.append("Exercise only with an adult supervising. Focus on technique, use bodyweight or light loads, and never lift to your maximum.")
    if profile.age_group == "senior":
        notices.append("Please speak to your doctor before beginning a new exercise routine. Progress slowly, and keep a sturdy support close by.")
    if profile.limitations:
        notices.append("You told us about a limitation. Exercises that commonly aggravate it were left out, but this is not medical advice. Check with a doctor or physiotherapist before you start.")
    if "other" in profile.limitations:
        notices.append("The app cannot adjust the plan for the \"other\" limitation you selected, so ask a professional which of these exercises suit you.")
    if profile.goal == "weight_management":
        notices.append("This plan covers exercise only. It does not include diet or calorie advice.")
    notices.append("Stop any exercise that causes pain, dizziness or unusual shortness of breath.")
    return notices


def _guideline_check(profile: Profile, sessions: list[Session]) -> GuidelineCheck:
    who = load_plan_rules()["who_2020"]
    target = who[profile.age_group]
    aerobic = round(sum(item.high for s in sessions for item in s.items if item.pattern == "cardio") / 60)
    strength = sum(1 for s in sessions if any(i.pattern in ("squat", "hinge", "push", "pull", "lunge") for i in s.items))
    balance = sum(1 for s in sessions if any(i.pattern == "balance" for i in s.items))

    notes = []
    if aerobic < target["aerobic_minutes_week"]:
        notes.append(
            f"This plan includes up to about {aerobic} minutes of cardio a week. WHO suggests {target['text']}. "
            "Everyday activity such as walking counts, and any amount is better than none."
        )
    if strength < target["strength_days"]:
        notes.append(f"This plan has strength work on {strength} day(s) a week, below the {target['strength_days']} WHO suggests. More available time would close that gap.")
    if target["balance_days"] is not None and balance < target["balance_days"]:
        notes.append(f"This plan has balance work on {balance} day(s) a week, below the {target['balance_days']} WHO suggests for older adults.")
    return GuidelineCheck(
        source=who["source"], guideline=target["text"], planned_aerobic_minutes=aerobic,
        target_aerobic_minutes=target["aerobic_minutes_week"], planned_strength_days=strength,
        target_strength_days=target["strength_days"], planned_balance_days=balance,
        target_balance_days=target["balance_days"], notes=notes,
    )


def require_safety_acceptance(profile: Profile) -> None:
    """Exercise guidance is withheld until the safety conditions are met. Raises PlanRefused if not."""
    if not profile.acknowledged_disclaimer:
        raise PlanRefused("Please read and accept the safety notice first.")
    if profile.age_group == "teen" and not profile.adult_supervision_confirmed:
        raise PlanRefused("Under-18s need to confirm that an adult will supervise their exercise.")


def generate_plan(profile: Profile, overrides: dict[str, str] | None = None) -> Plan:
    """Build a weekly plan. Overrides are accepted progressions and still pass the safety filter."""
    require_safety_acceptance(profile)

    unfilled: set[str] = set()
    sessions = [_build_session(day, kind, profile, overrides or {}, unfilled) for day, kind in _weekly_layout(profile)]
    return Plan(
        profile=profile, sessions=sessions, notices=_notices(profile),
        unfilled=sorted(_PATTERN_LABELS[p] for p in unfilled), guideline=_guideline_check(profile, sessions),
    )
