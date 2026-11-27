"""Analyse a clip or photo from the command line."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .engine.exercises import supported_exercises
from .engine.media import MediaError
from .engine.pipeline import analyse_photo, analyse_video
from .schemas import AnalysisResult

PHOTO_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def print_summary(result: AnalysisResult) -> None:
    print(f"\n{result.exercise_name} ({result.media_type}): {result.status}")
    print(f"View: {result.view.kind} (width ratio {result.view.width_ratio}), near side: {result.side}")
    q = result.quality
    print(f"Tracked {q.tracked_share:.0%} of frames, mean visibility {q.mean_visibility:.2f}, people in frame: {q.people_detected}")
    for reason in result.reasons:
        print(f"Note: {reason}")
    if result.status != "ok":
        for line in result.guidance:
            print(f"Try: {line}")
    if result.rep_count is not None:
        print(f"Reps: {result.rep_count} (count confidence: {result.rep_count_confidence})")
    for rep in result.reps:
        rom = f"{rep.range_of_motion_deg:.0f}°" if rep.range_of_motion_deg is not None else "n/a"
        print(f"  Rep {rep.index}: {rep.start_ms / 1000:.1f}-{rep.end_ms / 1000:.1f}s, {rep.duration_s:.1f}s, ROM {rom}")
    if result.hold:
        good = result.hold.good_form_s
        print(f"Hold: {result.hold.duration_s}s, " + ("time in good form not assessable from this view" if good is None else f"{good}s in good form"))
    if result.photo_phase:
        print(f"Phase shown: {result.photo_phase}")
    for check in result.checks:
        print(f"  [{check.status:<16}] {check.title}: {check.message}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="formvision", description=__doc__)
    parser.add_argument("media", type=Path)
    parser.add_argument("--exercise", required=True, choices=[s.id for s in supported_exercises()])
    parser.add_argument("--json", type=Path, help="Write the full result to this file")
    parser.add_argument("--with-track", action="store_true", help="Include the pose track in the JSON")
    args = parser.parse_args(argv)

    try:
        if args.media.suffix.lower() in PHOTO_SUFFIXES:
            result = analyse_photo(args.media, args.exercise)
        else:
            result, _ = analyse_video(args.media, args.exercise, include_track=args.with_track)
    except MediaError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print_summary(result)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(result.model_dump_json(indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
