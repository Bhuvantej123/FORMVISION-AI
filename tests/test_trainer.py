"""Library content, plan safety across every profile combination, progression and progress."""

from __future__ import annotations

import itertools
from datetime import date, timedelta

import pytest

from formvision.schemas import DISCLAIMER
from formvision.trainer.library import _check_links, all_exercises, all_routines, ContentError
from formvision.trainer.models import Exercise, Plan, PlanItem, Profile, StoredAnalysis, StoredWorkout, WorkoutEntry
from formvision.trainer.planner import PlanRefused, _prescribe, generate_plan, is_exercise_allowed
from formvision.trainer.progress import summarise
from formvision.trainer.progression import recommend_for_item, recommendations

AGES = ("teen", "young_adult", "adult", "senior")
LEVELS = ("beginner", "intermediate", "advanced", "veteran")
GOALS = ("general_fitness", "strength", "weight_management", "flexibility", "mobility")
EQUIPMENT = ("none", "home", "gym")
LIMITATION_SETS = ([], ["knee"], ["lower_back"], ["shoulder"], ["wrist"], ["balance"], ["other"], ["knee", "lower_back", "shoulder", "wrist", "balance"])


def profile(**changes) -> Profile:
    base = dict(
        age_group="adult", level="beginner", goal="general_fitness", equipment="none", days_per_week=3,
        minutes_per_session=40, acknowledged_disclaimer=True, adult_supervision_confirmed=True,
    )
    return Profile(**{**base, **changes})


def plan_items(plan: Plan):
    return [item for session in plan.sessions for item in session.items]


def every_profile():
    for combo in itertools.product(AGES, LEVELS, GOALS, EQUIPMENT, (1, 3, 5, 7), (10, 20, 45, 90), LIMITATION_SETS):
        age, level, goal, equipment, days, minutes, limits = combo
        yield profile(age_group=age, level=level, goal=goal, equipment=equipment, days_per_week=days, minutes_per_session=minutes, limitations=limits)


@pytest.fixture(scope="module")
def all_plans():
    return [generate_plan(p) for p in every_profile()]


# ------------------------------------------------------------ library


def test_library_covers_every_category_and_field():
    exercises = all_exercises()
    assert len(exercises) >= 30
    assert {e.category for e in exercises.values()} == {"strength", "cardio", "flexibility", "balance"}
    for exercise in exercises.values():
        assert exercise.target_muscles and exercise.starting_position and exercise.breathing
        assert len(exercise.steps) >= 2 and exercise.common_mistakes and exercise.safety_tips


def test_named_synopsis_movements_are_in_the_library():
    patterns = {e.pattern for e in all_exercises().values()}
    assert {"squat", "push", "lunge", "core", "pull", "hinge"} <= patterns
    assert {"bodyweight_squat", "pushup", "reverse_lunge", "plank", "dumbbell_row", "bodyweight_hip_hinge"} <= set(all_exercises())


def test_every_progressive_movement_has_a_beginner_to_advanced_chain():
    exercises = all_exercises().values()
    for pattern in ("squat", "hinge", "push", "pull", "core"):
        levels = {e.difficulty for e in exercises if e.pattern == pattern}
        assert {1, 2, 3, 4} <= levels, pattern


def test_form_check_flags_only_cover_what_the_engine_analyses():
    assert {e.form_check for e in all_exercises().values()} == {None, "squat", "pushup", "plank", "lunge"}


def test_warm_up_and_cool_down_routines_exist_including_gentle():
    routines = all_routines()
    for routine_id in ("warm_up_short", "warm_up_standard", "warm_up_gentle", "cool_down_short", "cool_down_standard", "cool_down_gentle"):
        assert routines[routine_id].steps


def test_broken_content_links_are_rejected():
    base = all_exercises()["pushup"].model_dump()
    bad = Exercise(**{**base, "harder": "does_not_exist"})
    with pytest.raises(ContentError):
        _check_links(bad, all_exercises())
    wrong_order = Exercise(**{**base, "harder": "wall_pushup"})
    with pytest.raises(ContentError):
        _check_links(wrong_order, all_exercises())


# ------------------------------------------------------------ plan safety across all profiles


def test_no_plan_breaks_a_safety_rule(all_plans):
    exercises = all_exercises()
    for plan in all_plans:
        p = plan.profile
        for session in plan.sessions:
            assert session.warm_up.kind == "warm_up" and session.cool_down.kind == "cool_down"
            assert session.items, "A session must contain real exercise"
            assert session.estimated_minutes <= p.minutes_per_session
            for item in session.items:
                e = exercises[item.exercise_id]
                assert not set(e.avoid_if) & set(p.limitations), (e.id, p)
                assert p.age_group not in e.not_for_ages, (e.id, p)
                assert is_exercise_allowed(e, p), (e.id, p)
                if p.age_group == "senior":
                    assert e.impact == "low", (e.id, p)
                if e.load == "external":
                    assert item.load_guidance
                if p.age_group == "teen" and e.load == "external":
                    assert "light" in item.load_guidance.lower()


def test_every_plan_keeps_the_disclaimer_and_right_notices(all_plans):
    for plan in all_plans:
        p = plan.profile
        assert DISCLAIMER in plan.notices
        text = " ".join(plan.notices).lower()
        if p.age_group == "teen":
            assert "adult supervising" in text
        if p.age_group == "senior":
            assert "doctor" in text
        if p.limitations:
            assert "not medical advice" in text
        if p.goal == "weight_management":
            assert "does not include diet" in text


def test_plan_matches_requested_days(all_plans):
    for plan in all_plans:
        assert len(plan.sessions) == plan.profile.days_per_week
        days = [s.day for s in plan.sessions]
        assert len(set(days)) == len(days)


def test_full_body_sessions_are_never_back_to_back(all_plans):
    for plan in all_plans:
        days = [s.day for s in plan.sessions if s.kind == "full_body"]
        assert all(b - a >= 2 for a, b in zip(days, days[1:])), plan.profile


def test_upper_and_lower_days_do_not_repeat_consecutively(all_plans):
    for plan in all_plans:
        by_day = {s.day: s.kind for s in plan.sessions}
        for day, kind in by_day.items():
            if kind in ("upper", "lower"):
                assert by_day.get(day + 1) != kind, plan.profile


def test_generation_is_deterministic():
    assert generate_plan(profile()).model_dump() == generate_plan(profile()).model_dump()


# ------------------------------------------------------------ each input changes the plan


def names(plan: Plan) -> set[str]:
    return {i.exercise_id for i in plan_items(plan)}


def test_age_changes_the_plan():
    senior = generate_plan(profile(age_group="senior"))
    adult = generate_plan(profile())
    assert names(senior) != names(adult)
    assert senior.sessions[0].items[0].pattern == "balance"
    assert senior.sessions[0].warm_up.gentle


def test_level_raises_difficulty():
    exercises = all_exercises()
    hardest = lambda level: max(exercises[i].difficulty for i in names(generate_plan(profile(level=level, minutes_per_session=90))))  # noqa: E731
    assert hardest("beginner") <= 2
    assert hardest("advanced") == 4


def test_veteran_avoids_high_impact_even_with_cap_at_advanced():
    plan = generate_plan(profile(level="veteran", minutes_per_session=90, days_per_week=5))
    assert all(all_exercises()[i].impact != "high" for i in names(plan))
    assert all("form" in i.effort for i in plan_items(plan) if i.unit == "reps")


def test_goal_changes_the_plan():
    weight = generate_plan(profile(goal="weight_management"))
    assert weight.sessions[0].items[0].pattern == "cardio"
    flexibility = generate_plan(profile(goal="flexibility"))
    assert sum(i.pattern == "mobility" for i in flexibility.sessions[0].items) >= 2
    strength = generate_plan(profile(goal="strength", level="intermediate", minutes_per_session=60))
    general = generate_plan(profile(goal="general_fitness", level="intermediate", minutes_per_session=60))
    assert strength.sessions[0].items[0].low < general.sessions[0].items[0].low


def test_equipment_changes_the_plan():
    without = generate_plan(profile(level="intermediate", minutes_per_session=60))
    with_kit = generate_plan(profile(level="intermediate", equipment="home", minutes_per_session=60))
    assert all(all_exercises()[i].equipment == "none" for i in names(without))
    assert any(all_exercises()[i].equipment == "home" for i in names(with_kit))


def test_available_time_changes_session_size_and_days():
    short = generate_plan(profile(minutes_per_session=10))
    long = generate_plan(profile(minutes_per_session=90))
    assert len(short.sessions[0].items) < len(long.sessions[0].items)
    assert short.sessions[0].warm_up.id == "warm_up_short"
    assert len(generate_plan(profile(days_per_week=5)).sessions) == 5


def test_limitations_remove_exercises_and_say_why():
    plain = generate_plan(profile(minutes_per_session=60))
    knee = generate_plan(profile(minutes_per_session=60, limitations=["knee"]))
    assert "bodyweight_squat" in names(plain) and "bodyweight_squat" not in names(knee)
    assert "sit_to_stand" in names(knee)
    assert any("limitation" in i.reason for i in plan_items(knee))


def test_beginners_are_limited_to_three_strength_days():
    plan = generate_plan(profile(days_per_week=7, goal="strength"))
    assert sum(s.kind != "movement" for s in plan.sessions) <= 3
    assert sum(s.kind == "movement" for s in plan.sessions) >= 4


def test_sets_are_shared_fairly_when_time_is_limited():
    """Regression: the first exercises took every set, leaving the last at one set."""
    for plan_profile in (profile(age_group="teen", level="intermediate", goal="strength", equipment="home", days_per_week=4, minutes_per_session=45), profile(level="intermediate", minutes_per_session=30)):
        session = generate_plan(plan_profile).sessions[0]
        sets = [i.sets for i in session.items if i.unit == "reps" and i.pattern != "mobility"]
        assert max(sets) - min(sets) <= 1, sets


def test_long_sessions_use_most_of_the_available_time():
    """Regression: 60-minute strength sessions stopped at about 33 minutes."""
    plan = generate_plan(profile(level="advanced", goal="strength", equipment="gym", days_per_week=5, minutes_per_session=60))
    assert all(s.estimated_minutes >= 45 for s in plan.sessions), [s.estimated_minutes for s in plan.sessions]


def test_mobility_drills_stay_gentle_whatever_the_goal():
    """Regression: cat-cow was prescribed as 3 x 5-8 under a strength goal."""
    dose = _prescribe(all_exercises()["cat_cow"], profile(level="advanced", goal="strength"), 3600)
    assert (dose["sets"], dose["low"], dose["high"]) == (2, 8, 12)


def test_jumping_is_short_and_never_follows_strength_work(all_plans):
    """Regression: an advanced plan prescribed 10 to 15 minutes of continuous jump squats after heavy squats."""
    exercises = all_exercises()
    seen_on_movement_day = False
    for plan in all_plans:
        for session in plan.sessions:
            for item in session.items:
                if exercises[item.exercise_id].impact == "high":
                    assert item.high <= 240, (item.name, item.high)
                    assert session.kind == "movement", (item.name, session.kind)
                    seen_on_movement_day = True
    assert seen_on_movement_day


def test_cardio_doses_stay_within_sensible_limits(all_plans):
    for plan in all_plans:
        for item in plan_items(plan):
            if item.pattern == "cardio":
                assert item.sets == 1 and item.low <= item.high <= 900, (item.name, item.high)


def test_strength_goal_with_equipment_uses_it():
    plan = generate_plan(profile(level="advanced", goal="strength", equipment="gym", days_per_week=4, minutes_per_session=60))
    ids = names(plan)
    assert {"barbell_back_squat", "barbell_bench_press", "barbell_rdl"} <= ids


def test_teens_and_seniors_never_get_barbell_lifts():
    for age in ("teen", "senior"):
        plan = generate_plan(profile(age_group=age, level="advanced", goal="strength", equipment="gym", days_per_week=5, minutes_per_session=90))
        assert not any(i.startswith("barbell") for i in names(plan))


def test_general_fitness_includes_cardio_in_ordinary_sessions():
    assert any(i.pattern == "cardio" for i in generate_plan(profile(minutes_per_session=30)).sessions[0].items)


def test_no_movement_type_goes_unfilled_without_a_limitation():
    """Regression: seniors with no equipment had no pulling work, and senior beginners no lunge."""
    for age, level, goal, kit in itertools.product(AGES, LEVELS, ("general_fitness", "strength"), EQUIPMENT):
        assert generate_plan(profile(age_group=age, level=level, goal=goal, equipment=kit, minutes_per_session=60)).unfilled == [], (age, level, goal, kit)


def test_every_plan_item_explains_itself():
    assert all(i.reason for i in plan_items(generate_plan(profile())))


def test_senior_prescription_is_gentle():
    plan = generate_plan(profile(age_group="senior", level="advanced", minutes_per_session=60))
    reps = [i for i in plan_items(plan) if i.unit == "reps" and i.pattern != "mobility"]
    assert reps and all(i.sets <= 2 and i.rest_s >= 90 for i in reps)


# ------------------------------------------------------------ refusals and honesty


def test_plan_requires_the_safety_notice_to_be_accepted():
    with pytest.raises(PlanRefused):
        generate_plan(profile(acknowledged_disclaimer=False))


def test_teen_plan_requires_adult_supervision():
    with pytest.raises(PlanRefused):
        generate_plan(profile(age_group="teen", adult_supervision_confirmed=False))
    assert generate_plan(profile(age_group="teen", adult_supervision_confirmed=True)).sessions


def test_under_13_is_not_an_accepted_age_group():
    with pytest.raises(ValueError):
        profile(age_group="child")


def test_guideline_gap_is_reported_honestly():
    plan = generate_plan(profile(days_per_week=1, minutes_per_session=10))
    assert plan.guideline.planned_aerobic_minutes < plan.guideline.target_aerobic_minutes
    assert plan.guideline.notes
    assert "150" in plan.guideline.notes[0]


def test_impossible_slots_are_reported_not_filled():
    plan = generate_plan(profile(age_group="senior", level="beginner", limitations=["knee"], minutes_per_session=60))
    assert "lunge" in plan.unfilled
    assert all(i.pattern != "lunge" for i in plan_items(plan))


def test_unsafe_override_is_ignored():
    plan = generate_plan(profile(limitations=["knee"], minutes_per_session=60), overrides={"squat": "bodyweight_squat"})
    assert "bodyweight_squat" not in names(plan)


def test_safe_override_is_used():
    plan = generate_plan(profile(minutes_per_session=60), overrides={"squat": "pause_squat"})
    assert "pause_squat" in names(plan) and "bodyweight_squat" not in names(plan)


# ------------------------------------------------------------ progression


ITEM = PlanItem(exercise_id="bodyweight_squat", name="Bodyweight squat", pattern="squat", sets=2, low=8, high=12, unit="reps", rest_s=60, reason="x", estimated_s=100)
TODAY = date(2026, 11, 8)


def workout(day: int, amounts=(12, 12), effort="ok", pain=False, exercise="bodyweight_squat", unit="reps", wid: int | None = None) -> StoredWorkout:
    entry = WorkoutEntry(exercise_id=exercise, unit=unit, amounts=list(amounts), target_sets=2, target_low=8, target_high=12, effort=effort, pain=pain)
    return StoredWorkout(id=wid or day, performed_on=TODAY - timedelta(days=30 - day), entries=[entry])


def analysis(day: int, checks: dict, exercise="squat", status="ok", view="side") -> StoredAnalysis:
    return StoredAnalysis(id=day, created_on=TODAY - timedelta(days=30 - day), exercise=exercise, media_type="video", status=status, view=view, checks=checks, rep_count=5)


def test_no_logs_gives_no_suggestion():
    result = recommend_for_item(ITEM, profile(), [], [])
    assert result.action == "not_enough_data" and result.next_exercise_id is None


def test_one_good_session_is_not_enough():
    assert recommend_for_item(ITEM, profile(), [workout(1)], []).action == "not_enough_data"


def test_two_sessions_at_the_top_suggest_harder_variation():
    result = recommend_for_item(ITEM, profile(), [workout(1), workout(2)], [])
    assert result.action == "progress_variation"
    assert result.next_exercise_id == "goblet_squat" or result.next_exercise_id == "pause_squat"
    assert all_exercises()[result.next_exercise_id].difficulty == 3
    assert all_exercises()[result.next_exercise_id].equipment == "none"


def test_seniors_need_a_longer_streak():
    senior = profile(age_group="senior", level="intermediate")
    assert recommend_for_item(ITEM, senior, [workout(1), workout(2)], []).action == "not_enough_data"
    assert recommend_for_item(ITEM, senior, [workout(1), workout(2), workout(3)], []).action == "progress_variation"


def test_falling_short_holds():
    assert recommend_for_item(ITEM, profile(), [workout(1), workout(2, amounts=(10, 9))], []).action == "hold"


def test_top_of_range_that_felt_hard_holds():
    assert recommend_for_item(ITEM, profile(), [workout(1, effort="hard"), workout(2, effort="hard")], []).action == "hold"


def test_pain_steps_back_and_advises_a_doctor():
    result = recommend_for_item(ITEM, profile(), [workout(1), workout(2), workout(3, pain=True)], [])
    assert result.action == "step_back" and result.consult_doctor
    assert result.next_exercise_id == "sit_to_stand"
    assert "doctor" in result.message


def test_pain_on_the_easiest_option_holds_and_advises_a_doctor():
    easiest = ITEM.model_copy(update={"exercise_id": "sit_to_stand", "name": "Sit-to-stand"})
    result = recommend_for_item(easiest, profile(), [workout(1, pain=True, exercise="sit_to_stand")], [])
    assert result.action == "hold" and result.consult_doctor and result.next_exercise_id is None


def test_repeatedly_too_hard_steps_back():
    logs = [workout(1, amounts=(5, 4), effort="hard"), workout(2, amounts=(6, 3), effort="hard")]
    assert recommend_for_item(ITEM, profile(), logs, []).action == "step_back"


def test_flagged_form_check_blocks_progression():
    logs = [workout(1), workout(2)]
    result = recommend_for_item(ITEM, profile(), logs, [analysis(2, {"squat_depth": "possible_issue"})])
    assert result.action == "hold" and "form check" in result.message


def test_only_the_newest_form_check_counts():
    logs = [workout(1), workout(2)]
    analyses = [analysis(1, {"squat_depth": "possible_issue"}), analysis(2, {"squat_depth": "good"})]
    assert recommend_for_item(ITEM, profile(), logs, analyses).action == "progress_variation"


def test_clips_that_could_not_be_assessed_do_not_count_as_form_evidence():
    logs = [workout(1), workout(2)]
    analyses = [analysis(2, {"squat_depth": "possible_issue"}, status="could_not_assess")]
    assert recommend_for_item(ITEM, profile(), logs, analyses).action == "progress_variation"


def test_top_of_chain_suggests_a_bigger_target_only():
    hardest = ITEM.model_copy(update={"exercise_id": "single_leg_box_squat", "name": "Single-leg box squat"})
    logs = [workout(1, exercise="single_leg_box_squat"), workout(2, exercise="single_leg_box_squat")]
    result = recommend_for_item(hardest, profile(level="advanced"), logs, [])
    assert result.action == "increase_target" and result.next_exercise_id is None


def test_progression_never_offers_an_unsafe_exercise():
    logs = [workout(1), workout(2)]
    result = recommend_for_item(ITEM, profile(limitations=["knee"]), logs, [])
    assert result.action == "increase_target"


def test_recommendations_cover_the_plan_without_duplicates():
    plan = generate_plan(profile(minutes_per_session=60))
    results = recommendations(plan.profile, plan, [], [])
    ids = [r.exercise_id for r in results]
    assert len(ids) == len(set(ids)) and "bodyweight_squat" in ids
    assert all(r.action == "not_enough_data" for r in results)
    assert all(r.pattern != "mobility" for r in results)


# ------------------------------------------------------------ progress


def test_empty_progress_invents_nothing():
    summary = summarise([], [], None, TODAY)
    assert not summary.has_data
    assert summary.total_workouts == 0 and summary.exercises == [] and summary.form == []
    assert all(w.workouts == 0 for w in summary.weeks)
    assert summary.planned_days_per_week is None


def test_progress_is_computed_only_from_logs():
    logs = [workout(1, amounts=(8, 8)), workout(10, amounts=(10, 9)), workout(30, amounts=(12, 11))]
    summary = summarise(logs, [], None, TODAY)
    assert summary.total_workouts == 3
    assert summary.workouts_last_7_days == 1
    trend = summary.exercises[0]
    assert trend.sessions == 3 and trend.best_set == 12
    assert [p.total for p in trend.points] == [16, 19, 23]
    assert sum(w.workouts for w in summary.weeks) >= 1


def test_form_trends_never_mix_camera_views_and_skip_unassessed_clips():
    analyses = [
        analysis(1, {"a": "good", "b": "possible_issue", "c": "could_not_assess"}, view="side"),
        analysis(2, {"a": "good"}, view="front"),
        analysis(3, {"a": "possible_issue"}, status="could_not_assess"),
    ]
    summary = summarise([], analyses, None, TODAY)
    assert {f.view for f in summary.form} == {"side", "front"}
    assert summary.analyses_not_assessed == 1
    side = next(f for f in summary.form if f.view == "side").points[0]
    assert (side.checks_assessed, side.checks_good, side.checks_flagged) == (2, 1, 1)


def test_planned_days_come_from_the_plan():
    plan = generate_plan(profile(days_per_week=4))
    assert summarise([workout(30)], [], plan, TODAY).planned_days_per_week == 4
