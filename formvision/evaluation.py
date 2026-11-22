"""Score the engine against the labelled clips in eval/manifest.json.

Take 1 clips are for tuning thresholds and take 2 clips are held out. Results are reported per
check with clip counts, so a small sample is plain to see. Nothing is scored for missing clips.
"""

from __future__ import annotations

import hashlib
import json
import statistics
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .engine.rules import RULES_DIR, CheckRule, load_common_rules, load_rules
from .schemas import AnalysisResult

MANIFEST = Path(__file__).resolve().parents[1] / "eval" / "manifest.json"
TAKES = {1: "tune", 2: "test"}
REP_TOLERANCE = 1

# Provisional targets from CLAUDE.md. A check that misses them is removed or demoted, never loosened to pass.
REP_TARGET = 0.90  # Share of clips counted within REP_TOLERANCE
PRECISION_TARGET = 0.80
RECALL_TARGET = 0.70
SPEED_TARGET = 2.0  # Processing time as a multiple of clip length, on CPU


def load_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def clip_filename(clip_id: str, take: int) -> str:
    return f"{clip_id}_{take}.mp4"


def photo_filename(photo_id: str) -> str:
    return f"{photo_id}.jpg"


def checks_for(exercise: str, view: str) -> list[str]:
    """Check ids that can run for this exercise from this camera view."""
    rules = (*load_rules(exercise), *load_common_rules())
    return [rule.id for rule in rules if view in rule.views]


@dataclass
class CheckScore:
    true_positive: int = 0
    false_positive: int = 0
    true_negative: int = 0
    false_negative: int = 0
    not_assessed: int = 0
    borderline: int = 0

    @property
    def precision(self) -> float | None:
        flagged = self.true_positive + self.false_positive
        return self.true_positive / flagged if flagged else None

    @property
    def recall(self) -> float | None:
        actual = self.true_positive + self.false_negative
        return self.true_positive / actual if actual else None


@dataclass
class CheckOutcome:
    """What one check said about one clip, with the measured value behind it."""

    check_id: str
    expected: bool
    status: str
    value: float | None
    reps_assessed: int
    reps_flagged: int


@dataclass
class ClipRecord:
    id: str
    exercise: str
    view: str
    status: str
    reasons: list[str]
    detected_view: str
    duration_s: float
    reps_expected: int | None
    reps_counted: int | None
    rep_count_confidence: str | None
    hold_s: float | None
    processing_s: float | None  # None when the run used cached pose and was not timed
    checks: list[CheckOutcome]

    @property
    def speed_ratio(self) -> float | None:
        if self.processing_s is None or self.duration_s <= 0:
            return None
        return self.processing_s / self.duration_s


@dataclass
class Scoreboard:
    clips_scored: int = 0
    reps_within_tolerance: int = 0
    reps_exact: int = 0
    reps_clips: int = 0
    checks: dict[str, CheckScore] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)
    records: list[ClipRecord] = field(default_factory=list)


def score_clip(board: Scoreboard, clip: dict[str, Any], result: AnalysisResult, processing_s: float | None = None) -> None:
    """Add one analysed clip to the scoreboard. A flag means status possible_issue."""
    board.clips_scored += 1
    by_id = {check.id: check for check in result.checks}
    board.records.append(ClipRecord(
        id=clip["id"], exercise=clip["exercise"], view=clip["view"], status=result.status, reasons=list(result.reasons),
        detected_view=result.view.kind, duration_s=result.quality.duration_s,
        reps_expected=clip.get("reps"), reps_counted=result.rep_count, rep_count_confidence=result.rep_count_confidence,
        hold_s=result.hold.duration_s if result.hold else None, processing_s=processing_s,
        checks=[
            CheckOutcome(
                check_id=check_id, expected=check_id in clip["expect"],
                status=by_id[check_id].status if check_id in by_id else "could_not_assess",
                value=by_id[check_id].value if check_id in by_id else None,
                reps_assessed=by_id[check_id].reps_assessed if check_id in by_id else 0,
                reps_flagged=by_id[check_id].reps_flagged if check_id in by_id else 0,
            )
            for check_id in checks_for(clip["exercise"], clip["view"])
        ],
    ))
    if result.status != "ok":
        board.failures.append(f"{clip['id']}: {result.status}: {'; '.join(result.reasons)}")
    if "reps" in clip:
        board.reps_clips += 1
        counted = result.rep_count or 0
        board.reps_exact += counted == clip["reps"]
        within = abs(counted - clip["reps"]) <= REP_TOLERANCE
        board.reps_within_tolerance += within
        if not within:
            board.failures.append(f"{clip['id']}: counted {counted} reps, expected {clip['reps']}")

    outcomes = {check.id: check.status for check in result.checks}
    for check_id in checks_for(clip["exercise"], clip["view"]):
        score = board.checks.setdefault(check_id, CheckScore())
        expected = check_id in clip["expect"]
        status = outcomes.get(check_id, "could_not_assess")
        if status == "could_not_assess":
            score.not_assessed += 1
            if expected:
                score.false_negative += 1
                board.failures.append(f"{clip['id']}: {check_id} could not be assessed")
            continue
        if status == "borderline":
            score.borderline += 1
        flagged = status == "possible_issue"
        if flagged and expected:
            score.true_positive += 1
        elif flagged:
            score.false_positive += 1
            board.failures.append(f"{clip['id']}: {check_id} flagged but should not be")
        elif expected:
            score.false_negative += 1
            board.failures.append(f"{clip['id']}: {check_id} expected but got {status}")
        else:
            score.true_negative += 1


def rules_fingerprint() -> str:
    """A short hash of every rules file, so each result names the exact thresholds it tested."""
    digest = hashlib.sha256()
    for path in sorted(RULES_DIR.glob("*.json")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:12]


def _rule(check_id: str, exercise: str) -> CheckRule:
    return next(rule for rule in (*load_rules(exercise), *load_common_rules()) if rule.id == check_id)


def threshold_evidence(records: list[ClipRecord]) -> dict[str, dict[str, Any]]:
    """For each check, where the clean clips and the fault clips actually fell, next to its thresholds.

    Values are the per-clip medians across reps. A clip flags when at least min_share of its reps pass
    the flag level, so a median just short of the flag can still flag. This shows evidence for tuning
    and never changes a threshold itself.
    """
    groups: dict[str, dict[str, Any]] = {}
    for record in records:
        for outcome in record.checks:
            if outcome.status == "could_not_assess" or outcome.value is None:
                continue
            entry = groups.setdefault(outcome.check_id, {"exercise": record.exercise, "clean": [], "fault": []})
            entry["fault" if outcome.expected else "clean"].append({"clip": record.id, "value": outcome.value, "status": outcome.status})

    evidence = {}
    for check_id, entry in sorted(groups.items()):
        rule = _rule(check_id, entry["exercise"])
        lower = rule.better == "lower"
        clean = [item["value"] for item in entry["clean"]]
        fault = [item["value"] for item in entry["fault"]]
        worst_clean = (max(clean) if lower else min(clean)) if clean else None
        mildest_fault = (min(fault) if lower else max(fault)) if fault else None
        separated = flag_fits = None
        if worst_clean is not None and mildest_fault is not None:
            separated = worst_clean < mildest_fault if lower else mildest_fault < worst_clean
            # No false alarm needs every clean clip short of the flag; no miss needs every fault clip past it.
            flag_fits = worst_clean < rule.flag <= mildest_fault if lower else mildest_fault <= rule.flag < worst_clean
        evidence[check_id] = {
            "better": rule.better, "good": rule.good, "flag": rule.flag, "unit": rule.unit.strip(), "min_share": rule.min_share,
            "clean": entry["clean"], "fault": entry["fault"],
            "worst_clean": worst_clean, "mildest_fault": mildest_fault,
            "gap": round(abs(mildest_fault - worst_clean), 3) if separated else None,
            "separated": separated, "flag_fits_gap": flag_fits,
        }
    return evidence


def check_verdict(score: CheckScore) -> str:
    if score.recall is None or score.precision is None:
        return "not enough data"
    if score.precision >= PRECISION_TARGET and score.recall >= RECALL_TARGET:
        return "meets target"
    return "below target"


def refusal_record(clip: dict[str, Any], result: AnalysisResult) -> dict[str, Any]:
    return {
        "id": clip["id"], "exercise": clip["exercise"], "expected": clip["expect_status"], "got": result.status,
        "passed": result.status == clip["expect_status"], "reasons": list(result.reasons),
    }


def photo_record(photo: dict[str, Any], result: AnalysisResult) -> dict[str, Any]:
    flagged = sorted(c.id for c in result.checks if c.status == "possible_issue")
    return {
        "id": photo["id"], "exercise": photo["exercise"], "status": result.status,
        "expected_phase": photo["expect_phase"], "phase": result.photo_phase,
        "expected_flags": sorted(photo["expect"]), "flagged": flagged,
        "passed": result.photo_phase == photo["expect_phase"] and flagged == sorted(photo["expect"]),
    }


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def build_report(
    board: Scoreboard, take: int, *, missing: list[str], refusals: list[dict[str, Any]], photos: list[dict[str, Any]],
    pose_model: str, machine: dict[str, Any], generated_at: str, earlier_fingerprints: list[str] | None = None,
) -> dict[str, Any]:
    """Everything one evaluation run found, as plain data for eval/results/ and the project report."""
    ratios = [r.speed_ratio for r in board.records if r.speed_ratio is not None]
    speed = None
    if ratios:
        ordered = sorted(ratios)
        speed = {
            "clips_timed": len(ordered), "median_ratio": round(statistics.median(ordered), 2), "max_ratio": round(ordered[-1], 2),
            "within_target": sum(r <= SPEED_TARGET for r in ordered), "target": SPEED_TARGET,
        }
    return {
        "take": take, "purpose": TAKES[take], "generated_at": generated_at,
        "rules_fingerprint": rules_fingerprint(), "earlier_fingerprints": earlier_fingerprints or [],
        "pose_model": pose_model, "machine": machine,
        "clips_scored": board.clips_scored, "clips_missing": missing,
        "reps": {
            "clips": board.reps_clips, "within_tolerance": board.reps_within_tolerance, "exact": board.reps_exact,
            "share_within_tolerance": _ratio(board.reps_within_tolerance, board.reps_clips), "target": REP_TARGET, "tolerance": REP_TOLERANCE,
        },
        "checks": {
            check_id: {**asdict(score), "precision": score.precision, "recall": score.recall, "verdict": check_verdict(score)}
            for check_id, score in sorted(board.checks.items())
        },
        "targets": {"precision": PRECISION_TARGET, "recall": RECALL_TARGET},
        "thresholds": threshold_evidence(board.records),
        "speed": speed,
        "clips": [{**asdict(r), "speed_ratio": r.speed_ratio} for r in board.records],
        "refusals": refusals, "photos": photos, "failures": list(board.failures),
    }


def _fmt(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def report_markdown(report: dict[str, Any]) -> str:
    """A readable version of build_report, for tuning sessions and the project report."""
    reps, machine = report["reps"], report["machine"]
    lines = [
        f"# Evaluation, take {report['take']} ({report['purpose']})",
        "",
        f"Generated {report['generated_at']} by `scripts/evaluate_clips.py`. Rules fingerprint `{report['rules_fingerprint']}`, pose model `{report['pose_model']}`.",
        f"Machine: {', '.join(f'{k} {v}' for k, v in machine.items() if v)}.",
        "",
        f"**{report['clips_scored']} labelled clips scored**, {len(report['clips_missing'])} not filmed. These results apply only to the people filmed.",
    ]
    if report["take"] == 2 and report["earlier_fingerprints"]:
        lines += ["", f"**Warning:** the held-out take was scored before with other rules ({', '.join(report['earlier_fingerprints'])}). Report that it was re-used."]
    lines += [
        "",
        "## Rep counting",
        "",
        f"{reps['within_tolerance']}/{reps['clips']} clips within ±{reps['tolerance']} ({_fmt(reps['share_within_tolerance'])}, target {reps['target']:.2f}), {reps['exact']}/{reps['clips']} exact.",
        "",
        "## Checks",
        "",
        f"A flag means *possible issue*. Borderline counts as not flagged. Targets: precision ≥ {report['targets']['precision']:.2f}, recall ≥ {report['targets']['recall']:.2f}.",
        "",
        "| Check | TP | FP | TN | FN | Borderline | Not assessed | Precision | Recall | Verdict |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for check_id, s in report["checks"].items():
        lines.append(f"| `{check_id}` | {s['true_positive']} | {s['false_positive']} | {s['true_negative']} | {s['false_negative']} | {s['borderline']} | {s['not_assessed']} | {_fmt(s['precision'])} | {_fmt(s['recall'])} | {s['verdict']} |")
    lines += [
        "",
        "## Threshold evidence",
        "",
        "Per-clip median values. *Worst clean* is the clean clip nearest a fault, and *mildest fault* is the fault clip nearest clean. "
        "The flag level fits when every clean clip is short of it and every fault clip reaches it. Keep the borderline band wider than the measured angle error.",
        "",
        "| Check | Better | Good | Flag | Worst clean | Mildest fault | Separated | Flag fits |",
        "|---|---|---|---|---|---|---|---|",
    ]
    yes_no = {True: "yes", False: "**no**", None: "n/a"}
    for check_id, t in report["thresholds"].items():
        lines.append(f"| `{check_id}` | {t['better']} | {t['good']:g} | {t['flag']:g} | {_fmt(t['worst_clean'])} | {_fmt(t['mildest_fault'])} | {yes_no[t['separated']]} | {yes_no[t['flag_fits_gap']]} |")
    lines += ["", "## Per clip", "", "| Clip | Status | Reps | Check | Expected | Got | Value | Reps flagged |", "|---|---|---|---|---|---|---|---|"]
    for clip in report["clips"]:
        amount = f"{clip['reps_counted']}/{clip['reps_expected']}" if clip["reps_expected"] is not None else (f"{_fmt(clip['hold_s'], 1)} s hold" if clip["hold_s"] is not None else "n/a")
        for i, c in enumerate(clip["checks"]):
            head = f"`{clip['id']}` | {clip['status']} | {amount}" if i == 0 else " | | "
            flagged = f"{c['reps_flagged']}/{c['reps_assessed']}" if c["reps_assessed"] else ""
            lines.append(f"| {head} | `{c['check_id']}` | {'flag' if c['expected'] else 'clean'} | {c['status']} | {_fmt(c['value'])} | {flagged} |")
    lines += ["", "## Speed", ""]
    speed = report["speed"]
    if speed is None:
        lines.append("Not measured. Run with `--timed`, which skips the pose cache.")
    else:
        lines.append(f"{speed['within_target']}/{speed['clips_timed']} clips within {speed['target']:g}× clip length. Median {speed['median_ratio']:.2f}×, slowest {speed['max_ratio']:.2f}×.")
    lines += ["", "## Refusals", ""]
    lines += [f"- {'PASS' if r['passed'] else 'FAIL'} `{r['id']}`: got `{r['got']}`, expected `{r['expected']}`. {'; '.join(r['reasons'])}" for r in report["refusals"]] or ["None filmed."]
    lines += ["", "## Photos", ""]
    lines += [f"- {'PASS' if p['passed'] else 'FAIL'} `{p['id']}`: phase {p['phase']} (expected {p['expected_phase']}), flagged {p['flagged'] or 'nothing'}" for p in report["photos"]] or ["None taken."]
    if report["failures"]:
        lines += ["", "## Problems to look at", ""] + [f"- {failure}" for failure in report["failures"]]
    return "\n".join(lines) + "\n"


def filming_guide(manifest: dict[str, Any]) -> str:
    """Write the human-readable checklist from the manifest, so the two cannot drift apart."""
    lines = [
        "# Filming guide for computer vision validation",
        "",
        "Generated from `eval/manifest.json` by `scripts/evaluate_clips.py --write-guide`. Save files in `data/samples/own/` with exactly these names.",
        "",
        "## Setup for every clip",
        "",
        "- **One steady shot:** phone on a tripod or propped up. No zooming, moving or cuts.",
        "- **Whole body in frame** for the whole clip, including feet and hands, with spare room around you.",
        "- **Only you in frame.** Plain background, good light, and fitted clothes in a colour that contrasts with the wall.",
        "- **Side view:** camera directly at your side, at hip height (floor height for push-ups and planks), 2 to 3 m away.",
        "- **Front view:** camera straight in front of you, at hip height, 3 m away.",
        "- **Landscape or portrait** are both fine. Keep your own count of reps if you do a different number from the table.",
        "",
        "## Safety when filming faults",
        "",
        "Bodyweight only. Exaggerate each fault gently, keep to the listed reps, and skip any clip that causes pain. The faults only need to be visible, not extreme.",
        "",
        "## Takes",
        "",
        "Film **take 1** of every clip for tuning. Film **take 2** on a different day or in different clothes. It is held out for testing and never used for tuning. A second person for take 2 would make the results stronger.",
        "",
        "**Priority 1** is the minimum set, and **Priority 2** completes coverage.",
        "",
        "## Video clips",
        "",
        "| Pri | Filename (take 1, then _2) | Camera | Variation | Reps or time | How to perform it | Expected observable issue | Check it should flag |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for clip in sorted(manifest["clips"], key=lambda c: (c["priority"], c["id"])):
        amount = f"{clip['reps']} reps" if "reps" in clip else f"{clip['seconds']} s"
        flags = ", ".join(f"`{c}`" for c in clip["expect"]) or "None"
        lines.append(f"| {clip['priority']} | `{clip_filename(clip['id'], 1)}` | {clip['view']} | {clip['variation']} | {amount} | {clip['perform']} | {clip['observable']} | {flags} |")
    lines += [
        "",
        "## Refusal clips (one take each)",
        "",
        "These prove the app says it cannot assess a clip rather than guessing.",
        "",
        "| Pri | Filename | Camera | Selected exercise | How to perform it | Expected result |",
        "|---|---|---|---|---|---|",
    ]
    for clip in sorted(manifest["refusals"], key=lambda c: (c["priority"], c["id"])):
        name = f"Reuses `{clip_filename(clip['source_clip'], 1)}`" if "source_clip" in clip else f"`{clip['id']}.mp4`"
        lines.append(f"| {clip['priority']} | {name} | {clip['camera']} | {clip['exercise']} | {clip['perform']} | `{clip['expect_status']}`. {clip['expect_note']} |")
    lines += [
        "",
        "## Photos",
        "",
        "| Pri | Filename | Camera | How to perform it | Phase it should detect | Check it should flag |",
        "|---|---|---|---|---|---|",
    ]
    for photo in sorted(manifest["photos"], key=lambda p: (p["priority"], p["id"])):
        flags = ", ".join(f"`{c}`" for c in photo["expect"]) or "None"
        lines.append(f"| {photo['priority']} | `{photo_filename(photo['id'])}` | {photo['view']} | {photo['perform']} | {photo['expect_phase']} | {flags} |")
    count_1 = sum(1 for c in manifest["clips"] if c["priority"] == 1) + sum(1 for c in manifest["refusals"] if c["priority"] == 1 and "source_clip" not in c)
    lines += ["", f"**Priority 1 total:** {count_1} video clips for take 1, plus {sum(1 for c in manifest['clips'] if c['priority'] == 1)} repeats for take 2, and {sum(1 for p in manifest['photos'] if p['priority'] == 1)} photos.", ""]
    return "\n".join(lines)
