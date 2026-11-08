"""SQLite persistence, including cascade deletion of a person's data."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from formvision.engine.exercises import get_exercise
from formvision.engine.pipeline import analyse_pose
from formvision.store import Store
from formvision.store.db import DuplicateProfile
from formvision.trainer.models import Profile, WorkoutEntry, WorkoutLog
from formvision.trainer.planner import generate_plan
from formvision.trainer.progress import summarise
from formvision.trainer.progression import recommendations

import synthetic as syn


@pytest.fixture
def store(tmp_path) -> Store:
    return Store(tmp_path / "test.sqlite3")


def profile(**changes) -> Profile:
    return Profile(**{**dict(age_group="adult", level="beginner", goal="general_fitness", equipment="none", days_per_week=3, minutes_per_session=40, acknowledged_disclaimer=True), **changes})


def log(day=date(2026, 11, 1), amounts=(12.0, 12.0), exercise="bodyweight_squat") -> WorkoutLog:
    return WorkoutLog(performed_on=day, entries=[WorkoutEntry(exercise_id=exercise, unit="reps", amounts=list(amounts), target_sets=2, target_low=8, target_high=12, effort="ok")])


def squat_result():
    frames = [syn.side_squat_frame(k) for k in syn.rep_curve(5, 172.0, 85.0)]
    return analyse_pose(get_exercise("squat"), syn.sequence_from_frames(frames), people=1, model="synthetic")


def test_profile_round_trip_and_update(store):
    pid = store.create_profile("Asha", profile(limitations=["knee"]))
    assert store.get_profile(pid).limitations == ["knee"]
    assert store.list_profiles() == [(pid, "Asha")]
    store.update_profile(pid, profile(level="advanced"))
    assert store.get_profile(pid).level == "advanced"


def test_duplicate_profile_names_are_refused(store):
    store.create_profile("Asha", profile())
    with pytest.raises(DuplicateProfile):
        store.create_profile("Asha", profile())


def test_unknown_profile_returns_nothing(store):
    assert store.get_profile(999) is None
    assert store.latest_plan(999) is None
    assert store.workouts(999) == []


def test_plan_round_trip_returns_latest(store):
    pid = store.create_profile("Asha", profile())
    store.save_plan(pid, generate_plan(profile(days_per_week=2)))
    newest = generate_plan(profile(days_per_week=4))
    store.save_plan(pid, newest)
    assert store.latest_plan(pid).model_dump() == newest.model_dump()


def test_workout_round_trip_preserves_every_field(store):
    pid = store.create_profile("Asha", profile())
    entry = WorkoutEntry(exercise_id="plank", unit="seconds", amounts=[20.5, 18.0], target_sets=2, target_low=15, target_high=20, effort="hard", pain=True)
    store.log_workout(pid, WorkoutLog(performed_on=date(2026, 11, 2), entries=[entry], notes="Felt tired"))
    saved = store.workouts(pid)[0]
    assert saved.performed_on == date(2026, 11, 2) and saved.notes == "Felt tired"
    assert saved.entries[0] == entry


def test_analysis_saves_measurements_without_frame_data(store):
    pid = store.create_profile("Asha", profile())
    result = squat_result()
    assert result.series is not None
    store.save_analysis(pid, result, created_on=date(2026, 11, 3))
    saved = store.analyses(pid)[0]
    assert saved.rep_count == 5 and saved.exercise == "squat" and saved.view == "side"
    assert saved.mean_rom_deg == pytest.approx(87.0, abs=5.0)
    assert saved.checks["squat_depth"] == "good"
    with sqlite3.connect(store.path) as connection:
        raw = connection.execute("SELECT result FROM analyses").fetchone()[0]
    assert "timestamps_ms" not in raw and "pose_track" not in raw


def test_overrides_replace_earlier_choice(store):
    pid = store.create_profile("Asha", profile())
    store.set_override(pid, "squat", "pause_squat")
    store.set_override(pid, "squat", "goblet_squat")
    assert store.overrides(pid) == {"squat": "goblet_squat"}


def test_deleting_a_profile_removes_everything(store):
    pid = store.create_profile("Asha", profile())
    other = store.create_profile("Ben", profile())
    store.save_plan(pid, generate_plan(profile()))
    store.log_workout(pid, log())
    store.log_workout(other, log())
    store.save_analysis(pid, squat_result())
    store.set_override(pid, "squat", "pause_squat")
    store.delete_profile(pid)

    with sqlite3.connect(store.path) as connection:
        for table in ("plans", "analyses", "variation_overrides"):
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
        assert connection.execute("SELECT COUNT(*) FROM workouts").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM workout_entries").fetchone()[0] == 1
    assert store.list_profiles() == [(other, "Ben")]


def test_data_survives_reopening(tmp_path):
    path = tmp_path / "again.sqlite3"
    pid = Store(path).create_profile("Asha", profile())
    assert Store(path).get_profile(pid) is not None


def test_full_journey_from_profile_to_accepted_progression(store):
    """Profile, plan, two logged sessions, a suggestion, acceptance, and a plan that reflects it."""
    person = profile(minutes_per_session=60)
    pid = store.create_profile("Asha", person)
    plan = generate_plan(person, store.overrides(pid))
    store.save_plan(pid, plan)
    item = next(i for i in plan.sessions[0].items if i.exercise_id == "bodyweight_squat")
    for day in (1, 3):
        entry = WorkoutEntry(exercise_id=item.exercise_id, unit=item.unit, amounts=[float(item.high)] * item.sets, target_sets=item.sets, target_low=item.low, target_high=item.high, effort="ok")
        store.log_workout(pid, WorkoutLog(performed_on=date(2026, 11, day), entries=[entry]))
    store.save_analysis(pid, squat_result(), created_on=date(2026, 11, 3))

    workouts, analyses = store.workouts(pid), store.analyses(pid)
    summary = summarise(workouts, analyses, plan, date(2026, 11, 5))
    assert summary.total_workouts == 2 and summary.form[0].points[0].rep_count == 5

    suggestion = next(r for r in recommendations(person, plan, workouts, analyses) if r.exercise_id == "bodyweight_squat")
    assert suggestion.action == "progress_variation"
    store.set_override(pid, suggestion.pattern, suggestion.next_exercise_id)
    updated = generate_plan(person, store.overrides(pid))
    ids = {i.exercise_id for s in updated.sessions for i in s.items}
    assert suggestion.next_exercise_id in ids and "bodyweight_squat" not in ids
