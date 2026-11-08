"""The video manifest must match the real rules, and scoring must count correctly."""

from __future__ import annotations

from formvision.engine.exercises import get_exercise, supported_exercises
from formvision.engine.pipeline import analyse_pose
from formvision.engine.rules import load_common_rules, load_rules
from formvision.evaluation import Scoreboard, checks_for, clip_filename, filming_guide, load_manifest, score_clip

import synthetic as syn

MANIFEST = load_manifest()


def test_every_expected_check_exists_and_can_run_from_that_view():
    for clip in MANIFEST["clips"] + MANIFEST["photos"]:
        assert set(clip["expect"]) <= set(checks_for(clip["exercise"], clip["view"])), clip["id"]


def test_every_form_check_has_a_clip_that_should_trigger_it():
    expected = {check for clip in MANIFEST["clips"] for check in clip["expect"]}
    for spec in supported_exercises():
        for rule in load_rules(spec.id):
            assert rule.id in expected, rule.id
    for rule in load_common_rules():
        assert rule.id in expected, rule.id


def test_every_exercise_and_supported_view_has_a_clean_clip():
    clean = {(c["exercise"], c["view"]) for c in MANIFEST["clips"] if not c["expect"]}
    for spec in supported_exercises():
        for view in spec.views:
            assert (spec.id, view) in clean, (spec.id, view)


def test_filenames_are_unique_and_every_clip_has_full_instructions():
    names = [c["id"] for c in MANIFEST["clips"] + MANIFEST["refusals"] + MANIFEST["photos"]]
    assert len(names) == len(set(names))
    for clip in MANIFEST["clips"]:
        assert clip["variation"] and clip["perform"] and clip["observable"]
        assert ("reps" in clip) != ("seconds" in clip), clip["id"]


def test_filming_guide_lists_every_file():
    guide = filming_guide(MANIFEST)
    for clip in MANIFEST["clips"]:
        assert clip_filename(clip["id"], 1) in guide


def result_for(frames):
    return analyse_pose(get_exercise("squat"), syn.sequence_from_frames(frames), people=1, model="synthetic")


def test_scoring_counts_true_and_false_flags():
    shallow = result_for([syn.side_squat_frame(k) for k in syn.rep_curve(8, 172.0, 135.0)])
    good = result_for([syn.side_squat_frame(k) for k in syn.rep_curve(8, 172.0, 85.0)])
    board = Scoreboard()
    score_clip(board, {"id": "a", "exercise": "squat", "view": "side", "reps": 8, "expect": ["squat_depth"]}, shallow)
    score_clip(board, {"id": "b", "exercise": "squat", "view": "side", "reps": 8, "expect": []}, good)
    score_clip(board, {"id": "c", "exercise": "squat", "view": "side", "reps": 8, "expect": []}, shallow)
    score_clip(board, {"id": "d", "exercise": "squat", "view": "side", "reps": 8, "expect": ["squat_depth"]}, good)
    depth = board.checks["squat_depth"]
    assert (depth.true_positive, depth.false_positive, depth.true_negative, depth.false_negative) == (1, 1, 1, 1)
    assert depth.precision == 0.5 and depth.recall == 0.5
    assert board.reps_exact == 4


def test_a_wrong_rep_count_is_reported():
    good = result_for([syn.side_squat_frame(k) for k in syn.rep_curve(5, 172.0, 85.0)])
    board = Scoreboard()
    score_clip(board, {"id": "a", "exercise": "squat", "view": "side", "reps": 8, "expect": []}, good)
    assert board.reps_within_tolerance == 0
    assert any("counted 5" in failure for failure in board.failures)


def test_no_data_means_no_scores_not_a_perfect_score():
    assert Scoreboard().checks == {}
    from formvision.evaluation import CheckScore
    assert CheckScore().precision is None and CheckScore().recall is None
