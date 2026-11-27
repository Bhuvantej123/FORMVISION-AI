"""Engine logic on stick figures with known angles and deliberately planted faults."""

from __future__ import annotations

import numpy as np
import pytest
import synthetic as syn

from formvision.engine.exercises import get_exercise
from formvision.engine.geometry import angle_from_vertical, joint_angle, signed_line_deviation
from formvision.engine.pipeline import analyse_photo_pose, analyse_pose
from formvision.engine.reps import count_reps
from formvision.engine.signals import clean_pose, fix_left_right_swaps
from formvision.engine.view import detect_view


def analyse(exercise: str, frames: list[np.ndarray], people: int = 1, **kwargs):
    return analyse_pose(get_exercise(exercise), syn.sequence_from_frames(frames, **kwargs), people=people, model="synthetic")


def status_of(result, check_id: str) -> str:
    return next(c for c in result.checks if c.id == check_id).status


def side_squats(bottom: float = 85.0, reps: int = 5, **frame_args) -> list[np.ndarray]:
    return [syn.side_squat_frame(k, **frame_args) for k in syn.rep_curve(reps, 172.0, bottom)]


# ------------------------------------------------------------ geometry


def test_joint_angle_known_values():
    b = np.array([0.0, 0.0])
    assert joint_angle(np.array([1.0, 0.0]), b, np.array([0.0, 1.0])) == pytest.approx(90.0)
    assert joint_angle(np.array([1.0, 0.0]), b, np.array([-1.0, 0.0])) == pytest.approx(180.0)
    assert joint_angle(np.array([1.0, 0.0]), b, np.array([1.0, 1.0])) == pytest.approx(45.0)


def test_tilt_and_line_deviation_signs():
    assert angle_from_vertical(np.array([0.0, 0.0]), np.array([0.0, 10.0])) == pytest.approx(0.0)
    assert angle_from_vertical(np.array([10.0, 0.0]), np.array([0.0, 10.0])) == pytest.approx(45.0)
    a, c = np.array([0.0, 0.0]), np.array([100.0, 0.0])
    assert signed_line_deviation(a, np.array([50.0, 10.0]), c) > 0  # Below the line in image terms
    assert signed_line_deviation(a, np.array([50.0, -10.0]), c) < 0


def test_synthetic_frame_has_the_requested_knee_angle():
    frame = syn.side_squat_frame(95.0)
    assert joint_angle(frame[23], frame[25], frame[27]) == pytest.approx(95.0, abs=0.01)


# ------------------------------------------------------------ signals and rep counting


def test_left_right_swap_is_undone():
    frames = [syn.side_squat_frame(170.0) + [i * 1.0, 0.0] for i in range(10)]
    xy = np.stack(frames)
    # Separate the legs so a swap is detectable, as in a walking or lunge stance.
    xy[:, [24, 26, 28, 30, 32], 0] += 200.0
    original = xy.copy()
    xy[5, [23, 24]] = xy[5, [24, 23]]
    xy[5, [25, 26]] = xy[5, [26, 25]]
    xy[5, [27, 28]] = xy[5, [28, 27]]
    xy[5, [29, 30]] = xy[5, [30, 29]]
    xy[5, [31, 32]] = xy[5, [32, 31]]
    fixed, _ = fix_left_right_swaps(xy, np.ones((10, 33)))
    assert np.allclose(fixed[5, 23:33], original[5, 23:33])


@pytest.mark.parametrize("fps", [24.0, 25.0, 30.0, 60.0])
def test_frame_rate_is_exact_so_overlays_stay_in_sync(fps):
    """Regression: rounded timestamps read 30 fps as 30.3, drifting the overlay over a long clip."""
    frames = [syn.side_squat_frame(170.0) for _ in range(int(fps * 30))]
    assert clean_pose(syn.sequence_from_frames(frames, fps=fps)).fps == fps


@pytest.mark.parametrize("reps", [1, 3, 8])
def test_count_reps_matches_known_count(reps):
    result = count_reps(syn.rep_curve(reps, 170.0, 85.0), 30.0, min_range=25.0)
    assert len(result.reps) == reps
    assert result.confidence == "high"


def test_small_wobbles_are_not_reps():
    t = np.linspace(0, 10, 300)
    assert count_reps(170.0 + 5.0 * np.sin(t * 6), 30.0, min_range=25.0).reps == []


def test_a_wobble_at_the_bottom_is_not_an_extra_rep():
    curve = syn.rep_curve(1, 170.0, 85.0, seconds_per_rep=4.0)
    curve = curve + 6.0 * np.sin(np.linspace(0, 30, len(curve)))
    assert len(count_reps(curve, 30.0, min_range=25.0).reps) == 1


def test_short_tracking_gaps_do_not_lose_a_rep():
    curve = syn.rep_curve(3, 170.0, 85.0)
    curve[100:108] = np.nan
    assert len(count_reps(curve, 30.0, min_range=25.0).reps) == 3


# ------------------------------------------------------------ view detection


def test_view_detection():
    assert detect_view(clean_pose(syn.sequence_from_frames(side_squats()))).kind == "side"
    fronts = [syn.front_squat_frame(d) for d in syn.rep_curve(3, 0.0, 1.0)]
    assert detect_view(clean_pose(syn.sequence_from_frames(fronts))).kind == "front"


# ------------------------------------------------------------ squat


def test_good_squat_passes_side_checks():
    result = analyse("squat", side_squats())
    assert result.status == "ok" and result.rep_count == 5
    for check in ("squat_depth", "squat_torso", "squat_heels", "squat_lockout"):
        assert status_of(result, check) == "good", check
    assert result.top_feedback == []
    assert result.reps[0].range_of_motion_deg == pytest.approx(87.0, abs=4.0)


def test_shallow_squat_is_flagged():
    result = analyse("squat", side_squats(bottom=135.0))
    assert status_of(result, "squat_depth") == "possible_issue"
    assert "squat_depth" in result.top_feedback


def test_forward_lean_is_flagged():
    # Upright when standing, folding forward only as the person lowers.
    frames = [syn.side_squat_frame(k, lean=10.0 + 62.0 * (172.0 - k) / 87.0) for k in syn.rep_curve(5, 172.0, 85.0)]
    assert status_of(analyse("squat", frames), "squat_torso") == "possible_issue"


def test_staying_folded_over_is_not_a_squat():
    assert analyse("squat", side_squats(lean=72.0)).status == "unsupported_movement"


def test_heel_lift_is_flagged():
    frames = [syn.side_squat_frame(k, heel_lift=0.3 * (172.0 - k) / 87.0) for k in syn.rep_curve(4, 172.0, 85.0)]
    assert status_of(analyse("squat", frames), "squat_heels") == "possible_issue"


def test_not_standing_up_fully_is_flagged():
    assert status_of(analyse("squat", [syn.side_squat_frame(k) for k in syn.rep_curve(4, 138.0, 85.0)]), "squat_lockout") == "possible_issue"


def test_side_checks_are_not_faked_from_the_front():
    frames = [syn.front_squat_frame(d, knee_gap=0.6) for d in syn.rep_curve(5, 0.0, 1.0)]
    result = analyse("squat", frames)
    assert result.rep_count == 5
    assert status_of(result, "squat_depth") == "could_not_assess"
    assert status_of(result, "squat_knee_tracking") == "possible_issue"
    assert result.reps[0].range_of_motion_deg is None


def test_knees_in_line_pass_from_the_front():
    frames = [syn.front_squat_frame(d, knee_gap=1.1) for d in syn.rep_curve(5, 0.0, 1.0)]
    assert status_of(analyse("squat", frames), "squat_knee_tracking") == "good"


def test_hip_shift_is_flagged_from_the_front():
    frames = [syn.front_squat_frame(d, hip_shift=0.35) for d in syn.rep_curve(5, 0.0, 1.0)]
    assert status_of(analyse("squat", frames), "squat_hip_shift") == "possible_issue"


# ------------------------------------------------------------ push-up


def pushups(bottom: float = 80.0, top: float = 170.0, sag: float = 0.0, reps: int = 5) -> list[np.ndarray]:
    return [syn.pushup_frame(e, sag=sag) for e in syn.rep_curve(reps, top, bottom)]


def test_good_pushup():
    result = analyse("pushup", pushups())
    assert result.status == "ok" and result.rep_count == 5
    for check in ("pushup_depth", "pushup_lockout", "pushup_hip_sag", "pushup_hip_pike"):
        assert status_of(result, check) == "good", check


def test_shallow_pushup_and_sagging_hips_are_flagged():
    assert status_of(analyse("pushup", pushups(bottom=130.0)), "pushup_depth") == "possible_issue"
    assert status_of(analyse("pushup", pushups(sag=30.0)), "pushup_hip_sag") == "possible_issue"
    assert status_of(analyse("pushup", pushups(sag=-40.0)), "pushup_hip_pike") == "possible_issue"


# ------------------------------------------------------------ plank


def planks(sag: float = 0.0, seconds: float = 8.0) -> list[np.ndarray]:
    return [syn.pushup_frame(170.0, sag=sag) for _ in range(int(seconds * 30))]


def test_good_plank_reports_hold_time_not_reps():
    result = analyse("plank", planks())
    assert result.status == "ok"
    assert result.rep_count is None
    assert result.hold.duration_s == pytest.approx(8.0, abs=0.2)
    assert result.hold.good_form_s == pytest.approx(8.0, abs=0.3)
    assert status_of(result, "plank_hip_sag") == "good"


def test_sagging_plank_is_flagged_and_loses_good_form_time():
    result = analyse("plank", planks(sag=28.0))
    assert status_of(result, "plank_hip_sag") == "possible_issue"
    assert result.hold.good_form_s < 1.0


def test_piked_plank_is_flagged_as_hips_too_high():
    result = analyse("plank", planks(sag=-28.0))
    assert status_of(result, "plank_hip_pike") == "possible_issue"
    assert status_of(result, "plank_hip_sag") == "good"
    assert result.hold.good_form_s < 1.0


def test_hips_starting_to_sag_midway_reduce_good_form_time():
    frames = planks(seconds=4.0) + planks(sag=28.0, seconds=4.0)
    result = analyse("plank", frames)
    assert 2.5 < result.hold.good_form_s < 5.5


# ------------------------------------------------------------ lunge


def lunges(bottom: float = 92.0, lean: float = 5.0, reps: int = 5) -> list[np.ndarray]:
    return [syn.lunge_frame(k, k + 5.0, lean=lean) for k in syn.rep_curve(reps, 170.0, bottom)]


def test_good_lunge():
    result = analyse("lunge", lunges())
    assert result.status == "ok" and result.rep_count == 5
    assert status_of(result, "lunge_depth") == "good"
    assert status_of(result, "lunge_torso") == "good"


def test_shallow_lunge_and_leaning_torso_are_flagged():
    assert status_of(analyse("lunge", lunges(bottom=140.0)), "lunge_depth") == "possible_issue"
    assert status_of(analyse("lunge", lunges(lean=50.0)), "lunge_torso") == "possible_issue"


# ------------------------------------------------------------ honest "could not assess"


def test_wrong_exercise_is_rejected():
    assert analyse("pushup", side_squats()).status == "unsupported_movement"
    assert analyse("squat", pushups()).status == "unsupported_movement"
    assert analyse("lunge", side_squats()).status == "unsupported_movement"
    assert analyse("plank", pushups(bottom=70.0)).status == "unsupported_movement"


def test_no_movement_gives_no_reps():
    result = analyse("squat", [syn.side_squat_frame(170.0) for _ in range(150)])
    assert result.status == "could_not_assess" and result.rep_count == 0


def test_standing_still_is_not_a_plank():
    result = analyse("plank", [syn.side_squat_frame(170.0) for _ in range(150)])
    assert result.status == "could_not_assess"
    assert result.hold is None


def test_too_short_clip():
    assert analyse("squat", side_squats(reps=1)[:30]).status == "could_not_assess"


def test_person_lost_for_most_of_the_clip():
    sequence = syn.sequence_from_frames(side_squats())
    sequence.image[50:] = np.nan
    result = analyse_pose(get_exercise("squat"), sequence, people=1, model="synthetic")
    assert result.status == "could_not_assess" and "tracked" in result.reasons[0]


def test_two_people_are_refused():
    assert analyse("squat", side_squats(), people=2).status == "could_not_assess"


def test_hidden_ankles_are_named():
    sequence = syn.sequence_from_frames(side_squats())
    sequence.visibility[:, 25:33] = 0.1
    result = analyse_pose(get_exercise("squat"), sequence, people=1, model="synthetic")
    assert result.status == "could_not_assess" and "knees and ankles" in result.reasons[0]


def test_camera_cut_is_refused():
    frames = side_squats()
    for i in range(2 * len(frames) // 3, len(frames)):
        frames[i] = frames[i] * 0.45 + [100.0, 100.0]
    assert "camera" in analyse("squat", frames).reasons[0].lower()


def test_low_confidence_check_is_not_guessed():
    sequence = syn.sequence_from_frames(side_squats())
    sequence.visibility[:, [29, 30]] = 0.2  # Heels hidden, everything else clear
    result = analyse_pose(get_exercise("squat"), sequence, people=1, model="synthetic")
    assert status_of(result, "squat_heels") == "could_not_assess"
    assert status_of(result, "squat_depth") == "good"


# ------------------------------------------------------------ consistency


def test_varying_depth_is_reported():
    curve = np.concatenate([syn.rep_curve(1, 172.0, b) for b in (80.0, 120.0, 85.0, 125.0, 80.0)])
    result = analyse("squat", [syn.side_squat_frame(k) for k in curve])
    assert result.consistency.depth_spread > 30
    assert status_of(result, "depth_consistency") == "possible_issue"


def test_changing_tempo_is_reported():
    curve = np.concatenate([syn.rep_curve(1, 172.0, 85.0, seconds_per_rep=s) for s in (1.0, 4.0, 1.0, 4.0)])
    result = analyse("squat", [syn.side_squat_frame(k) for k in curve])
    assert status_of(result, "tempo_consistency") == "possible_issue"


def test_long_video_says_it_was_cut_short(tmp_path, monkeypatch):
    """Regression: videos over the time limit were cut silently."""
    import av

    from formvision.engine import pipeline

    source = tmp_path / "long.mp4"
    with av.open(str(source), "w") as output:
        stream = output.add_stream("libx264", rate=30)
        stream.width, stream.height, stream.pix_fmt = 64, 64, "yuv420p"
        for _ in range(90):
            for packet in stream.encode(av.VideoFrame.from_ndarray(np.zeros((64, 64, 3), dtype=np.uint8), format="rgb24")):
                output.mux(packet)
        for packet in stream.encode():
            output.mux(packet)

    class Fake:
        name = "fake"

        def process_frames(self, frames, *, on_progress=None):
            list(frames)
            return syn.sequence_from_frames(side_squats())

        def count_people(self, rgb):
            return 1

    monkeypatch.setattr(pipeline, "MAX_DURATION_S", 2.0)
    result, _ = pipeline.analyse_video(source, "squat", work_dir=tmp_path / "work", backend=Fake())
    assert any("were analysed" in reason for reason in result.reasons)


def test_consistency_needs_three_reps():
    result = analyse("squat", side_squats(reps=2))
    assert status_of(result, "depth_consistency") == "could_not_assess"


# ------------------------------------------------------------ photos


def photo(exercise: str, frame: np.ndarray):
    return analyse_photo_pose(get_exercise(exercise), syn.sequence_from_frames([frame], noise=0.0), people=1, model="synthetic")


def test_photo_only_judges_the_phase_it_shows():
    bottom = photo("squat", syn.side_squat_frame(85.0))
    assert bottom.photo_phase == "bottom"
    assert status_of(bottom, "squat_depth") == "good"
    assert status_of(bottom, "squat_lockout") == "could_not_assess"
    assert status_of(bottom, "squat_heels") == "could_not_assess"

    standing = photo("squat", syn.side_squat_frame(172.0))
    assert standing.photo_phase == "top"
    assert status_of(standing, "squat_depth") == "could_not_assess"
    assert status_of(standing, "squat_lockout") == "good"


def test_plank_photo_flags_sagging_hips():
    result = photo("plank", syn.pushup_frame(170.0, sag=28.0))
    assert result.photo_phase == "hold"
    assert status_of(result, "plank_hip_sag") == "possible_issue"


def test_result_is_json_serialisable():
    assert analyse("squat", side_squats()).model_dump_json()
