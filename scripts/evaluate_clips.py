"""Run the engine on your own labelled clips and print real accuracy tables.

Usage:
  python scripts/evaluate_clips.py --take 1            # Tuning clips
  python scripts/evaluate_clips.py --take 2            # Held-out clips: use once tuning is done
  python scripts/evaluate_clips.py --write-guide       # Regenerate eval/FILMING_GUIDE.md
"""

from __future__ import annotations

import argparse
from pathlib import Path

from formvision.engine.pipeline import analyse_photo, analyse_video
from formvision.engine.pose import MediaPipeBackend
from formvision.evaluation import MANIFEST, Scoreboard, clip_filename, filming_guide, load_manifest, photo_filename, score_clip

CLIPS = Path("data/samples/own")


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--take", type=int, default=1, choices=[1, 2])
    parser.add_argument("--clips", type=Path, default=CLIPS)
    parser.add_argument("--write-guide", action="store_true")
    args = parser.parse_args()
    manifest = load_manifest()

    if args.write_guide:
        target = MANIFEST.parent / "FILMING_GUIDE.md"
        target.write_text(filming_guide(manifest), encoding="utf-8")
        print(f"Wrote {target}")
        return

    backend = MediaPipeBackend()
    board = Scoreboard()
    missing = []
    for clip in manifest["clips"]:
        path = args.clips / clip_filename(clip["id"], args.take)
        if not path.exists():
            missing.append(path.name)
            continue
        result, _ = analyse_video(path, clip["exercise"], backend=backend)
        score_clip(board, clip, result)

    print(f"Take {args.take}: scored {board.clips_scored} clips, {len(missing)} not filmed yet.")
    if board.reps_clips:
        print(f"Rep count: {board.reps_within_tolerance}/{board.reps_clips} within ±1, {board.reps_exact}/{board.reps_clips} exact.")
    print(f"\n{'Check':<26}{'TP':>4}{'FP':>4}{'TN':>4}{'FN':>4}{'Border':>8}{'N/A':>5}{'Precision':>11}{'Recall':>8}")
    for check_id, score in sorted(board.checks.items()):
        print(f"{check_id:<26}{score.true_positive:>4}{score.false_positive:>4}{score.true_negative:>4}{score.false_negative:>4}{score.borderline:>8}{score.not_assessed:>5}{percent(score.precision):>11}{percent(score.recall):>8}")

    print("\nRefusal clips:")
    for clip in manifest["refusals"]:
        name = clip_filename(clip["source_clip"], 1) if "source_clip" in clip else f"{clip['id']}.mp4"
        path = args.clips / name
        if not path.exists():
            print(f"  {clip['id']}: not filmed")
            continue
        result, _ = analyse_video(path, clip["exercise"], backend=backend)
        verdict = "PASS" if result.status == clip["expect_status"] else "FAIL"
        print(f"  {verdict} {clip['id']}: got {result.status}, expected {clip['expect_status']}. {'; '.join(result.reasons)}")

    print("\nPhotos:")
    for photo in manifest["photos"]:
        path = args.clips / photo_filename(photo["id"])
        if not path.exists():
            print(f"  {photo['id']}: not taken")
            continue
        result = analyse_photo(path, photo["exercise"], backend=backend)
        flagged = {c.id for c in result.checks if c.status == "possible_issue"}
        passed = result.photo_phase == photo["expect_phase"] and set(photo["expect"]) == flagged
        print(f"  {'PASS' if passed else 'FAIL'} {photo['id']}: phase {result.photo_phase}, flagged {sorted(flagged)}")

    if board.failures:
        print("\nProblems to look at:")
        for failure in board.failures:
            print(f"  {failure}")


if __name__ == "__main__":
    main()
