"""Run the engine on your own labelled clips, print real accuracy tables and save them for the report.

Usage:
  python scripts/evaluate_clips.py --take 1            # Tuning clips. Fast on re-runs, because pose is cached
  python scripts/evaluate_clips.py --take 2 --timed    # Held-out clips, once tuning is done, with speed measured
  python scripts/evaluate_clips.py --write-guide       # Regenerate eval/FILMING_GUIDE.md

Results go to eval/results/take<N>.json and take<N>.md. They hold measurements only, never video.
--timed skips the pose cache and works in a temporary folder, so each clip is processed from scratch.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from formvision.engine.pipeline import analyse_photo, analyse_video
from formvision.engine.pose import MediaPipeBackend
from formvision.evaluation import (
    MANIFEST, Scoreboard, build_report, clip_filename, filming_guide, load_manifest, photo_filename, photo_record,
    refusal_record, report_markdown, rules_fingerprint, score_clip,
)

CLIPS = Path("data/samples/own")
RESULTS = MANIFEST.parent / "results"


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def run_video(path: Path, exercise: str, backend: MediaPipeBackend, timed: bool):
    if not timed:
        return analyse_video(path, exercise, backend=backend)[0], None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        start = time.perf_counter()
        result, _ = analyse_video(path, exercise, work_dir=work, backend=backend)
        return result, time.perf_counter() - start


def earlier_fingerprints(path: Path) -> list[str]:
    """Rules versions this take was scored with before, so re-using the held-out take stays visible."""
    if not path.exists():
        return []
    previous = json.loads(path.read_text(encoding="utf-8"))
    seen = [*previous.get("earlier_fingerprints", []), previous["rules_fingerprint"]]
    current = rules_fingerprint()
    return [f for i, f in enumerate(seen) if f != current and f not in seen[:i]]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--take", type=int, default=1, choices=[1, 2])
    parser.add_argument("--clips", type=Path, default=CLIPS)
    parser.add_argument("--out", type=Path, default=RESULTS)
    parser.add_argument("--timed", action="store_true", help="Measure processing speed without the pose cache")
    parser.add_argument("--machine", default="", help='Describe the laptop for the speed results, e.g. "8 GB RAM, i5-8250U"')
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
        print(f"  {clip['id']}...", flush=True)
        result, seconds = run_video(path, clip["exercise"], backend, args.timed)
        score_clip(board, clip, result, seconds)

    refusals = []
    for clip in manifest["refusals"]:
        name = clip_filename(clip["source_clip"], 1) if "source_clip" in clip else f"{clip['id']}.mp4"
        path = args.clips / name
        if path.exists():
            refusals.append(refusal_record(clip, analyse_video(path, clip["exercise"], backend=backend)[0]))

    photos = []
    for photo in manifest["photos"]:
        path = args.clips / photo_filename(photo["id"])
        if path.exists():
            photos.append(photo_record(photo, analyse_photo(path, photo["exercise"], backend=backend)))

    args.out.mkdir(parents=True, exist_ok=True)
    json_path, md_path = args.out / f"take{args.take}.json", args.out / f"take{args.take}.md"
    report = build_report(
        board, args.take, missing=missing, refusals=refusals, photos=photos, pose_model=backend.name,
        machine={"note": args.machine, "platform": platform.platform(), "processor": platform.processor(), "cpus": os.cpu_count()},
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), earlier_fingerprints=earlier_fingerprints(json_path),
    )
    json_path.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(report_markdown(report), encoding="utf-8")

    reps = report["reps"]
    print(f"\nTake {args.take}: scored {board.clips_scored} clips, {len(missing)} not filmed yet. Rules {report['rules_fingerprint']}.")
    if reps["clips"]:
        print(f"Rep count: {reps['within_tolerance']}/{reps['clips']} within ±1, {reps['exact']}/{reps['clips']} exact.")
    print(f"\n{'Check':<26}{'TP':>4}{'FP':>4}{'TN':>4}{'FN':>4}{'Border':>8}{'N/A':>5}{'Precision':>11}{'Recall':>8}  Verdict")
    for check_id, s in report["checks"].items():
        print(f"{check_id:<26}{s['true_positive']:>4}{s['false_positive']:>4}{s['true_negative']:>4}{s['false_negative']:>4}{s['borderline']:>8}{s['not_assessed']:>5}{percent(s['precision']):>11}{percent(s['recall']):>8}  {s['verdict']}")
    if report["speed"]:
        speed = report["speed"]
        print(f"\nSpeed: {speed['within_target']}/{speed['clips_timed']} clips within {speed['target']:g}x clip length, median {speed['median_ratio']:.2f}x, slowest {speed['max_ratio']:.2f}x.")
    if args.take == 2 and report["earlier_fingerprints"]:
        print(f"\nWarning: take 2 was scored before with other rules ({', '.join(report['earlier_fingerprints'])}). The report records this.")
    print(f"\nRefusals {sum(r['passed'] for r in refusals)}/{len(refusals)} passed, photos {sum(p['passed'] for p in photos)}/{len(photos)} passed.")
    print(f"Wrote {json_path} and {md_path}, including the threshold evidence and per-clip values.")


if __name__ == "__main__":
    main()
