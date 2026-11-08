"""Render the temporary test page with real results and fail on any exception."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from formvision.engine.pipeline import analyse_video

APP = str(Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py")
SAMPLES = Path("data/samples/commons")

pytestmark = pytest.mark.footage


def page_with(outcome=None) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=120)
    if outcome is not None:
        app.session_state["outcome"] = outcome
    return app.run()


def test_page_loads_without_a_result():
    assert not page_with().exception


def test_all_tabs_work_for_a_person_with_a_plan_and_history():
    """Create the person through the core, then render every tab with no exception."""
    import os
    from datetime import date

    from formvision.store import Store
    from formvision.trainer.models import Profile, WorkoutEntry, WorkoutLog
    from formvision.trainer.planner import generate_plan

    store = Store(os.environ["FORMVISION_DB"])
    person = Profile(age_group="senior", level="beginner", goal="mobility", equipment="none", days_per_week=3, minutes_per_session=30, limitations=["knee"], acknowledged_disclaimer=True)
    pid = store.create_profile("Test person", person)
    plan = generate_plan(person)
    store.save_plan(pid, plan)
    item = plan.sessions[0].items[0]
    for day in (1, 2, 3):
        entry = WorkoutEntry(exercise_id=item.exercise_id, unit=item.unit, amounts=[float(item.high)] * item.sets, target_sets=item.sets, target_low=item.low, target_high=item.high, effort="ok")
        store.log_workout(pid, WorkoutLog(performed_on=date(2026, 11, day), entries=[entry]))

    app = AppTest.from_file(APP, default_timeout=120)
    app.session_state["active_profile"] = pid
    app.run()
    assert not app.exception
    assert [m.value for m in app.metric if m.label == "Workouts logged"] == ["3"]
    page_text = " ".join(w.value for w in app.warning)
    assert "not a substitute" in page_text and "doctor" in page_text


def _person_in_store():
    import os

    from formvision.store import Store
    from formvision.trainer.models import Profile

    store = Store(os.environ["FORMVISION_DB"])
    person = Profile(age_group="adult", level="beginner", goal="general_fitness", equipment="none", days_per_week=3, minutes_per_session=30, acknowledged_disclaimer=True)
    return store, store.create_profile("Uploader", person)


def _analyse_button(app):
    return next(button for button in app.button if button.label == "Analyse")


def test_uploading_a_real_video_analyses_it_and_saves_to_history():
    clip = SAMPLES / "squat_frontal_raise.webm"
    if not clip.exists():
        pytest.skip("Sample clip missing")
    store, pid = _person_in_store()
    app = AppTest.from_file(APP, default_timeout=180)
    app.session_state["active_profile"] = pid
    app.run()
    app.file_uploader[0].upload("my clip.webm", clip.read_bytes(), "video/webm").run()
    _analyse_button(app).click().run()
    assert not app.exception
    assert [m.value for m in app.metric if m.label == "Reps"] == ["6"]
    saved = store.analyses(pid)
    assert len(saved) == 1 and saved[0].rep_count == 6 and saved[0].view == "side"


def test_uploading_a_broken_file_shows_a_clear_error():
    app = page_with()
    app.file_uploader[0].upload("broken.mp4", b"not really a video", "video/mp4").run()
    _analyse_button(app).click().run()
    assert not app.exception
    assert any("could not be opened" in e.value for e in app.error)


def test_profile_form_refuses_without_the_safety_notice():
    app = page_with()
    app.text_input(key="profile_name").set_value("New person")
    app.button[0].click().run()
    assert not app.exception
    assert any("safety notice" in e.value for e in app.error)
    assert app.session_state["active_profile"] is None


def test_page_renders_a_full_video_result():
    clip = SAMPLES / "squat_frontal_raise.webm"
    if not clip.exists():
        pytest.skip("Sample clip missing")
    result, video = analyse_video(clip, "squat", include_track=True)
    app = page_with(("video", result, video, None))
    assert not app.exception
    assert [m.value for m in app.metric if m.label == "Reps"] == ["6"]


def test_page_explains_a_refused_clip():
    clip = SAMPLES / "pushup_interval.webm"
    if not clip.exists():
        pytest.skip("Sample clip missing")
    result, video = analyse_video(clip, "squat", include_track=True)
    app = page_with(("video", result, video, None))
    assert not app.exception
    assert any("doesn't look like" in e.value for e in app.error)
