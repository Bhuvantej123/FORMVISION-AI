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


# ---------------------------------------------------------------- tuning evidence and saved reports

from formvision.evaluation import build_report, report_markdown, rules_fingerprint, threshold_evidence  # noqa: E402

SHALLOW = [syn.side_squat_frame(k) for k in syn.rep_curve(8, 172.0, 135.0)]
DEEP = [syn.side_squat_frame(k) for k in syn.rep_curve(8, 172.0, 85.0)]
BENT_TOP = [syn.side_squat_frame(k) for k in syn.rep_curve(8, 140.0, 85.0)]


def side_clip(clip_id, expect):
    return {"id": clip_id, "exercise": "squat", "view": "side", "reps": 8, "expect": expect}


def report_for(board, take=1, **extra):
    return build_report(board, take, missing=[], refusals=[], photos=[], pose_model="synthetic", machine={"cpus": 4}, generated_at="2026-11-22T00:00:00+00:00", **extra)


def test_records_keep_the_measured_value_of_every_check_for_tuning():
    board = Scoreboard()
    score_clip(board, side_clip("a", ["squat_depth"]), result_for(SHALLOW))
    record = board.records[0]
    depth = next(c for c in record.checks if c.check_id == "squat_depth")
    assert depth.expected and depth.status == "possible_issue"
    assert 125 < depth.value < 145 and depth.reps_flagged == depth.reps_assessed == 8
    assert {c.check_id for c in record.checks} == set(checks_for("squat", "side"))
    assert record.processing_s is None and record.speed_ratio is None


def test_threshold_evidence_shows_where_clean_and_fault_clips_fall():
    board = Scoreboard()
    score_clip(board, side_clip("deep", []), result_for(DEEP))
    score_clip(board, side_clip("shallow", ["squat_depth"]), result_for(SHALLOW))
    score_clip(board, side_clip("bent", ["squat_lockout"]), result_for(BENT_TOP))
    evidence = threshold_evidence(board.records)

    depth = evidence["squat_depth"]  # Lower is better
    assert depth["worst_clean"] < depth["flag"] <= depth["mildest_fault"]
    assert depth["separated"] and depth["flag_fits_gap"] and depth["gap"] > 0
    assert [item["clip"] for item in depth["fault"]] == ["shallow"]

    lockout = evidence["squat_lockout"]  # Higher is better, so the comparison mirrors
    assert lockout["better"] == "higher" and [item["clip"] for item in lockout["fault"]] == ["bent"]
    assert lockout["separated"] and lockout["flag_fits_gap"]


def test_overlapping_clean_and_fault_values_are_reported_as_not_separated():
    board = Scoreboard()
    score_clip(board, side_clip("labelled_fault_but_deep", ["squat_depth"]), result_for(DEEP))
    score_clip(board, side_clip("clean_but_shallow", []), result_for(SHALLOW))
    depth = threshold_evidence(board.records)["squat_depth"]
    assert depth["separated"] is False and depth["flag_fits_gap"] is False and depth["gap"] is None


def test_a_check_with_only_clean_clips_has_no_verdict_or_gap():
    board = Scoreboard()
    score_clip(board, side_clip("deep", []), result_for(DEEP))
    report = report_for(board)
    assert report["checks"]["squat_depth"]["verdict"] == "not enough data"
    assert report["thresholds"]["squat_depth"]["separated"] is None


def test_verdicts_follow_the_targets():
    board = Scoreboard()
    score_clip(board, side_clip("deep", []), result_for(DEEP))
    score_clip(board, side_clip("shallow", ["squat_depth"]), result_for(SHALLOW))
    assert report_for(board)["checks"]["squat_depth"]["verdict"] == "meets target"
    score_clip(board, side_clip("shallow_mislabelled", []), result_for(SHALLOW))  # Precision falls to 0.5
    assert report_for(board)["checks"]["squat_depth"]["verdict"] == "below target"


def test_speed_is_only_reported_when_clips_were_timed():
    board = Scoreboard()
    score_clip(board, side_clip("deep", []), result_for(DEEP))
    assert report_for(board)["speed"] is None
    assert "Not measured" in report_markdown(report_for(board))

    duration = board.records[0].duration_s
    score_clip(board, side_clip("shallow", ["squat_depth"]), result_for(SHALLOW), processing_s=duration * 3)
    speed = report_for(board)["speed"]
    assert speed["clips_timed"] == 1 and speed["max_ratio"] == 3.0 and speed["within_target"] == 0


def test_saved_report_is_json_and_markdown_names_rules_and_clip_counts():
    import json

    board = Scoreboard()
    score_clip(board, side_clip("deep", []), result_for(DEEP))
    score_clip(board, side_clip("shallow", ["squat_depth"]), result_for(SHALLOW))
    report = report_for(board)
    assert json.loads(json.dumps(report))["clips_scored"] == 2
    text = report_markdown(report)
    assert rules_fingerprint() in text and "2 labelled clips scored" in text
    assert "`squat_depth`" in text and "`deep`" in text and "`shallow`" in text


def test_rules_fingerprint_is_stable():
    assert rules_fingerprint() == rules_fingerprint() and len(rules_fingerprint()) == 12


def test_re_using_the_held_out_take_is_flagged_in_the_report():
    board = Scoreboard()
    score_clip(board, side_clip("deep", []), result_for(DEEP))
    assert "Warning" not in report_markdown(report_for(board, take=2))
    assert "Warning" in report_markdown(report_for(board, take=2, earlier_fingerprints=["abc123abc123"]))
