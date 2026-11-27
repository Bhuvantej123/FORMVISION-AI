"""Temporary test interface. All logic lives in formvision/, and React replaces this later."""

from __future__ import annotations

import os
import shutil
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from formvision.engine.exercises import get_exercise, supported_exercises
from formvision.engine.media import MediaError, iter_frames
from formvision.engine.pipeline import analyse_photo, analyse_video
from formvision.engine.pose import MediaPipeBackend
from formvision.engine.render import draw_frame_from_track, render_overlay_video
from formvision.schemas import DISCLAIMER
from formvision.store import Store
from formvision.store.db import DuplicateProfile
from formvision.trainer.library import all_exercises
from formvision.trainer.models import AGE_BANDS, Profile, WorkoutEntry, WorkoutLog
from formvision.trainer.planner import PlanRefused, generate_plan
from formvision.trainer.progress import summarise
from formvision.trainer.progression import recommendations

VIDEO_TYPES = ["mp4", "mov", "webm", "avi", "mkv", "m4v"]
PHOTO_TYPES = ["jpg", "jpeg", "png", "webp"]
WORK_DIR = Path("data/streamlit_session")
STATUS_LABELS = {
    "good": ("Good", "green"),
    "borderline": ("Borderline", "orange"),
    "possible_issue": ("Possible issue", "red"),
    "could_not_assess": ("Couldn't assess", "gray"),
}

st.set_page_config(page_title="FORMVISION AI (test build)", layout="wide")
st.title("FORMVISION AI")
st.caption("Temporary test interface")


@st.cache_resource
def get_backend() -> MediaPipeBackend:
    return MediaPipeBackend()


@st.cache_resource
def clear_previous_session_videos() -> bool:
    """Uploaded videos are never kept: copies from an earlier run of this server are removed."""
    shutil.rmtree(WORK_DIR, ignore_errors=True)
    return True


clear_previous_session_videos()


store = Store(os.environ.get("FORMVISION_DB", "data/formvision.sqlite3"))


# ---------------------------------------------------------------- analysis results


def show_checks(result) -> None:
    ranked = [c for rid in result.top_feedback for c in result.checks if c.id == rid]
    if ranked:
        st.subheader("What to work on")
        for check in ranked:
            label, colour = STATUS_LABELS[check.status]
            st.markdown(f":{colour}[**{label}: {check.title}**]  \n{check.message}  \n**Try this:** {check.cue}  \n*Why it matters: {check.why}*")

    good = [c for c in result.checks if c.status == "good"]
    if good:
        st.subheader("What went well")
        for check in good:
            st.markdown(f":green[**{check.title}**]: {check.message}")

    unassessed = [c for c in result.checks if c.status == "could_not_assess"]
    if unassessed:
        with st.expander(f"Not checked in this analysis ({len(unassessed)})"):
            for check in unassessed:
                st.markdown(f"**{check.title}**: {check.message}")
    st.info("Lower-back rounding, bracing and muscle activation cannot be seen by this camera-based check.")


def evidence_frames(result, video: Path) -> None:
    """Show the moment behind each finding, with the skeleton drawn on it."""
    moments = {
        check.title: check.evidence_ms
        for rid in result.top_feedback
        for check in result.checks
        if check.id == rid and check.evidence_ms is not None
    }
    if not moments or result.pose_track is None:
        return
    wanted = {int(round(ms / 1000 * result.quality.fps)): title for title, ms in moments.items()}
    st.subheader("Where we saw it")
    columns = st.columns(max(1, len(wanted)))
    position = 0
    for index, _, rgb in iter_frames(video):
        if index in wanted:
            columns[position].image(draw_frame_from_track(rgb, result.pose_track, index), caption=wanted[index])
            position += 1


def show_video_result(result, video: Path) -> None:
    for reason in result.reasons:
        st.warning(reason)
    if result.status != "ok":
        st.error("We couldn't assess this clip." if result.status == "could_not_assess" else "This doesn't look like the selected exercise.")
        for line in result.guidance:
            st.markdown(f"**Try this:** {line}")
        return

    left, right = st.columns(2)
    with left:
        if result.pose_track is not None:
            overlay = WORK_DIR / "overlay" / f"{video.stem}.mp4"
            if not overlay.exists():
                render_overlay_video(video, result.pose_track, overlay)
            st.video(str(overlay))
        else:
            st.video(str(video))
    with right:
        if result.hold:
            st.metric("Hold time", f"{result.hold.duration_s:.1f} s")
            good = result.hold.good_form_s
            st.metric("Time in good form", "Couldn't assess" if good is None else f"{good:.1f} s")
        else:
            confidence = f"count confidence: {result.rep_count_confidence}"
            st.metric("Reps", result.rep_count, help=confidence)
            roms = [r.range_of_motion_deg for r in result.reps if r.range_of_motion_deg is not None]
            if roms:
                st.metric("Average range of motion", f"{np.mean(roms):.0f}°")
        st.caption(f"Camera view: {result.view.kind}. Thresholds are {result.thresholds_status}.")
        if result.reps:
            st.dataframe(pd.DataFrame([
                {"Rep": r.index, "Time (s)": round(r.duration_s, 1), "Down (s)": round(r.down_s, 1), "Up (s)": round(r.up_s, 1), "ROM (°)": r.range_of_motion_deg}
                for r in result.reps
            ]), hide_index=True)

    show_checks(result)
    evidence_frames(result, video)

    if result.series:
        degree_series = [name for name, unit in result.series.units.items() if unit == "deg"]
        chosen = st.multiselect("Measurements over time", degree_series, default=degree_series[:1])
        if chosen:
            frame = pd.DataFrame({name: result.series.series[name] for name in chosen}, index=np.array(result.series.timestamps_ms) / 1000)
            st.line_chart(frame, x_label="seconds", y_label="degrees")


def show_photo_result(result, image_path: Path) -> None:
    for reason in result.reasons:
        st.warning(reason)
    if result.status != "ok":
        st.error("We couldn't assess this photo." if result.status == "could_not_assess" else "This doesn't look like the selected exercise.")
        for line in result.guidance:
            st.markdown(f"**Try this:** {line}")
    left, right = st.columns(2)
    left.image(str(image_path))
    with right:
        if result.photo_phase:
            st.metric("Position shown", result.photo_phase)
        st.caption(f"Camera view: {result.view.kind}. A photo shows one moment, so reps and range of motion need a video.")
    if result.status == "ok":
        show_checks(result)


# ---------------------------------------------------------------- tabs


def profile_tab(active_id: int | None) -> None:
    current = store.get_profile(active_id) if active_id else None
    st.subheader("Update profile" if current else "Create a profile")
    st.warning(DISCLAIMER)

    def index(options, value, fallback=0):
        return options.index(value) if current else fallback

    ages, levels, goals, kit = list(AGE_BANDS), ["beginner", "intermediate", "advanced", "veteran"], ["general_fitness", "strength", "weight_management", "flexibility", "mobility"], ["none", "home", "gym"]
    with st.form("profile"):
        name = st.text_input("Name", disabled=bool(current), key="profile_name")
        age = st.selectbox("Age group", ages, index=index(ages, current.age_group if current else None), format_func=lambda a: f"{a.replace('_', ' ')} ({AGE_BANDS[a]})")
        st.caption("Under-13s are not supported.")
        level = st.selectbox("Fitness level", levels, index=index(levels, current.level if current else None))
        goal = st.selectbox("Goal", goals, index=index(goals, current.goal if current else None), format_func=lambda g: g.replace("_", " "))
        equipment = st.selectbox("Equipment", kit, index=index(kit, current.equipment if current else None))
        days = st.slider("Days per week", 1, 7, current.days_per_week if current else 3)
        minutes = st.slider("Minutes per session", 10, 120, current.minutes_per_session if current else 30, step=5)
        limitations = st.multiselect("Limitations (optional)", ["knee", "lower_back", "shoulder", "wrist", "balance", "other"], default=current.limitations if current else [])
        accepted = st.checkbox("I have read and accept the safety notice", value=current.acknowledged_disclaimer if current else False)
        supervised = st.checkbox("Under 18: an adult will supervise my exercise", value=current.adult_supervision_confirmed if current else False)
        submitted = st.form_submit_button("Save profile and build plan")

    if submitted:
        details = Profile(age_group=age, level=level, goal=goal, equipment=equipment, days_per_week=days, minutes_per_session=minutes, limitations=limitations, acknowledged_disclaimer=accepted, adult_supervision_confirmed=supervised)
        try:
            plan = generate_plan(details, store.overrides(active_id) if active_id else {})
        except PlanRefused as refused:
            st.error(str(refused))
            return
        if current:
            store.update_profile(active_id, details)
            store.save_plan(active_id, plan)
        elif not name.strip():
            st.error("Please enter a name.")
            return
        else:
            try:
                new_id = store.create_profile(name.strip(), details)
            except DuplicateProfile as duplicate:
                st.error(str(duplicate))
                return
            store.save_plan(new_id, plan)
            st.session_state["active_profile"] = new_id
        st.success("Saved. Open My plan to see it.")
        st.rerun()

    if active_id and st.button("Delete this profile and all its data"):
        store.delete_profile(active_id)
        st.session_state.pop("active_profile", None)
        st.rerun()


def plan_tab(active_id: int | None) -> None:
    plan = store.latest_plan(active_id) if active_id else None
    if plan is None:
        st.info("Create a profile to get a plan.")
        return
    for notice in plan.notices:
        st.warning(notice)
    for note in plan.guideline.notes:
        st.info(note)
    if plan.unfilled:
        st.info(f"No suitable exercise was available for: {', '.join(plan.unfilled)}. Consider asking a professional for options.")
    for session in plan.sessions:
        st.subheader(f"{session.day_name}: {session.kind.replace('_', ' ')} (about {session.estimated_minutes:.0f} min)")
        st.markdown(f"**Warm-up:** {session.warm_up.name}: " + ", ".join(step.name for step in session.warm_up.steps))
        st.dataframe(pd.DataFrame([
            {
                "Exercise": i.name, "Sets": i.sets, "Target": f"{i.low}-{i.high} {i.unit}" + (" per side" if i.per_side else ""),
                "Rest (s)": i.rest_s, "Form check": "Yes" if i.form_check else "", "Why": i.reason,
            }
            for i in session.items
        ]), hide_index=True, width="stretch")
        st.markdown(f"**Cool-down:** {session.cool_down.name}: " + ", ".join(step.name for step in session.cool_down.steps))


def library_tab() -> None:
    exercises = all_exercises()
    categories = sorted({e.category for e in exercises.values()})
    category = st.selectbox("Category", categories)
    options = [e for e in exercises.values() if e.category == category]
    exercise = st.selectbox("Exercise", options, format_func=lambda e: e.name, key="library_exercise")
    st.subheader(exercise.name)
    st.markdown(f"**Target muscles:** {', '.join(exercise.target_muscles)}")
    st.markdown(f"**Starting position:** {exercise.starting_position}")
    st.markdown("**Steps:**\n" + "\n".join(f"{n}. {step}" for n, step in enumerate(exercise.steps, 1)))
    st.markdown(f"**Breathing:** {exercise.breathing}")
    st.markdown("**Common mistakes:**\n" + "\n".join(f"- {m}" for m in exercise.common_mistakes))
    st.markdown("**Safety tips:**\n" + "\n".join(f"- {t}" for t in exercise.safety_tips))
    if exercise.easier:
        st.markdown(f"**Easier:** {exercises[exercise.easier].name}")
    if exercise.harder:
        st.markdown(f"**Harder:** {exercises[exercise.harder].name}")
    st.caption("Form analysis available." if exercise.form_check else "Guidance only. Form analysis is not available for this exercise.")


def analyse_tab(active_id: int | None) -> None:
    names = {spec.name: spec.id for spec in supported_exercises()}
    exercise_id = names[st.selectbox("Exercise", list(names), key="analyse_exercise")]
    st.caption(get_exercise(exercise_id).camera_guide)
    if not active_id:
        st.caption("Select a profile to save this analysis to your history.")
    upload = st.file_uploader("Upload a video or photo", type=VIDEO_TYPES + PHOTO_TYPES)

    if upload is not None and st.button("Analyse", type="primary"):
        suffix = Path(upload.name).suffix.lower()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"upload{suffix}"
            path.write_bytes(upload.getbuffer())
            try:
                if suffix.lstrip(".") in PHOTO_TYPES:
                    result = analyse_photo(path, exercise_id, backend=get_backend())
                    st.session_state["outcome"] = ("photo", result, upload.getvalue(), suffix)
                else:
                    bar = st.progress(0.0, "Starting")
                    result, video = analyse_video(
                        path, exercise_id, backend=get_backend(), work_dir=WORK_DIR, include_track=True,
                        on_progress=lambda stage, fraction: bar.progress(min(1.0, fraction), stage),
                    )
                    bar.empty()
                    st.session_state["outcome"] = ("video", result, video, None)
                if active_id:
                    store.save_analysis(active_id, result)
            except MediaError as error:
                st.session_state.pop("outcome", None)
                st.error(str(error))

    outcome = st.session_state.get("outcome")
    if outcome and outcome[1].exercise == exercise_id:
        kind, result, payload, suffix = outcome
        if kind == "video":
            show_video_result(result, payload)
        else:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
                handle.write(payload)
            show_photo_result(result, Path(handle.name))
        st.caption(result.disclaimer)


def log_tab(active_id: int | None) -> None:
    plan = store.latest_plan(active_id) if active_id else None
    if plan is None:
        st.info("Create a profile and plan before logging a workout.")
        return
    session = st.selectbox("Session", plan.sessions, format_func=lambda s: f"{s.day_name}: {s.kind.replace('_', ' ')}")
    with st.form(f"log_{session.day}"):
        performed_on = st.date_input("Date", value=date.today(), max_value=date.today())
        rows = []
        for item in session.items:
            st.markdown(f"**{item.name}**: target {item.sets} × {item.low}-{item.high} {item.unit}" + (" per side" if item.per_side else ""))
            sets_col, amount_col, effort_col, pain_col = st.columns(4)
            sets_done = sets_col.number_input("Sets done", 0, 10, 0, key=f"sets_{session.day}_{item.exercise_id}")
            amount = amount_col.number_input(f"{item.unit.capitalize()} per set", 0, 3600, 0, key=f"amount_{session.day}_{item.exercise_id}")
            effort = effort_col.selectbox("How it felt", ["ok", "easy", "hard"], key=f"effort_{session.day}_{item.exercise_id}")
            pain = pain_col.checkbox("Pain?", key=f"pain_{session.day}_{item.exercise_id}")
            rows.append((item, sets_done, amount, effort, pain))
        notes = st.text_input("Notes (optional)")
        saved = st.form_submit_button("Save workout")
    if saved:
        entries = [
            WorkoutEntry(exercise_id=i.exercise_id, unit=i.unit, amounts=[float(amount)] * sets_done, target_sets=i.sets, target_low=i.low, target_high=i.high, effort=effort, pain=pain)
            for i, sets_done, amount, effort, pain in rows
            if sets_done > 0 and amount > 0
        ]
        if not entries:
            st.error("Enter the sets and amount for at least one exercise.")
            return
        store.log_workout(active_id, WorkoutLog(performed_on=performed_on, entries=entries, notes=notes))
        st.success(f"Logged {len(entries)} exercise(s).")


def progress_tab(active_id: int | None) -> None:
    if not active_id:
        st.info("Select a profile to see progress.")
        return
    plan = store.latest_plan(active_id)
    profile = store.get_profile(active_id)
    workouts, analyses = store.workouts(active_id), store.analyses(active_id)
    summary = summarise(workouts, analyses, plan, date.today())
    if not summary.has_data:
        st.info("No workouts or analyses yet. Your progress will appear here once you log one.")
    else:
        left, middle, right = st.columns(3)
        left.metric("Workouts logged", summary.total_workouts)
        middle.metric("In the last 7 days", summary.workouts_last_7_days)
        if summary.planned_days_per_week is not None:
            right.metric("Planned days per week", summary.planned_days_per_week)
        st.bar_chart(pd.DataFrame({"Workouts": [w.workouts for w in summary.weeks]}, index=[w.week_start.isoformat() for w in summary.weeks]))
        for trend in summary.exercises:
            st.markdown(f"**{trend.name}**: {trend.sessions} session(s), best set {trend.best_set:g} {trend.unit}")
            if trend.sessions > 1:
                st.line_chart(pd.DataFrame({"Best set": [p.best_set for p in trend.points]}, index=[p.day.isoformat() for p in trend.points]))
        for form in summary.form:
            st.markdown(f"**Form checks: {form.exercise}, {form.view} view ({form.media_type})**")
            st.dataframe(pd.DataFrame([p.model_dump() for p in form.points]), hide_index=True)
        if summary.analyses_not_assessed:
            st.caption(f"{summary.analyses_not_assessed} upload(s) could not be assessed and are not counted above.")

    if plan is None:
        return
    st.subheader("Suggestions")
    for suggestion in recommendations(profile, plan, workouts, analyses):
        st.markdown(f"**{suggestion.exercise_name}**: {suggestion.message}")
        if suggestion.next_exercise_id and st.button(f"Switch to {suggestion.next_exercise_name}", key=f"accept_{suggestion.exercise_id}"):
            store.set_override(active_id, suggestion.pattern, suggestion.next_exercise_id)
            store.save_plan(active_id, generate_plan(profile, store.overrides(active_id)))
            st.rerun()


# ---------------------------------------------------------------- page

profiles = dict(store.list_profiles())
with st.sidebar:
    st.subheader("Profile")
    options = [None, *profiles]
    remembered = st.session_state.get("active_profile")
    active = st.selectbox("Active profile", options, index=options.index(remembered) if remembered in options else 0, format_func=lambda p: profiles.get(p, "New profile"))
    st.session_state["active_profile"] = active

tabs = st.tabs(["Profile", "My plan", "Library", "Analyse", "Log workout", "Progress"])
with tabs[0]:
    profile_tab(active)
with tabs[1]:
    plan_tab(active)
with tabs[2]:
    library_tab()
with tabs[3]:
    analyse_tab(active)
with tabs[4]:
    log_tab(active)
with tabs[5]:
    progress_tab(active)
