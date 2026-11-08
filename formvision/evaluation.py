"""Score the engine against the labelled clips in eval/manifest.json.

Take 1 clips are for tuning thresholds and take 2 clips are held out. Results are reported per
check with clip counts, so a small sample is plain to see. Nothing is scored for missing clips.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .engine.rules import load_common_rules, load_rules
from .schemas import AnalysisResult

MANIFEST = Path(__file__).resolve().parents[1] / "eval" / "manifest.json"
TAKES = {1: "tune", 2: "test"}
REP_TOLERANCE = 1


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
class Scoreboard:
    clips_scored: int = 0
    reps_within_tolerance: int = 0
    reps_exact: int = 0
    reps_clips: int = 0
    checks: dict[str, CheckScore] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)


def score_clip(board: Scoreboard, clip: dict[str, Any], result: AnalysisResult) -> None:
    """Add one analysed clip to the scoreboard. A flag means status possible_issue."""
    board.clips_scored += 1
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
