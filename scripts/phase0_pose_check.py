"""Phase 0: compare pose models on real clips. Reports speed, tracking and visibility.

Usage: python scripts/phase0_pose_check.py [--seconds 20] clip [clip ...]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import cv2
import numpy as np

from formvision.engine.landmarks import BODY_LANDMARKS
from formvision.engine.media import iter_frames, normalise_video
from formvision.engine.pose import MediaPipeBackend
from formvision.engine.render import contact_sheet, draw_skeleton

OUT = Path("data/phase0")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clips", nargs="+", type=Path)
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--models", nargs="+", default=["lite", "full", "heavy"])
    args = parser.parse_args()

    print(f"{'clip':<24}{'model':<7}{'frames':>7}{'ms/frame':>10}{'x realtime':>11}{'tracked %':>11}{'body vis':>10}{'jitter px':>11}")
    for clip in args.clips:
        started = time.perf_counter()
        info = normalise_video(clip, OUT / f"{clip.stem}.mp4", max_duration_s=args.seconds, start_s=args.start)
        normalise_ms = (time.perf_counter() - started) * 1000
        for variant in args.models:
            backend = MediaPipeBackend(variant)
            started = time.perf_counter()
            seq = backend.process_frames(iter_frames(info.path))
            per_frame = (time.perf_counter() - started) * 1000 / seq.frame_count
            tracked = seq.detected.mean() * 100
            body_visibility = seq.visibility[seq.detected][:, list(BODY_LANDMARKS)].mean() if seq.detected.any() else 0.0
            # Median frame-to-frame movement on the body: a rough measure of landmark noise.
            xy = seq.pixels()[:, list(BODY_LANDMARKS)]
            jitter = np.nanmedian(np.linalg.norm(np.diff(xy, axis=0), axis=2)) if seq.detected.sum() > 2 else float("nan")
            print(f"{clip.stem:<24}{variant:<7}{seq.frame_count:>7}{per_frame:>10.1f}{1000 / per_frame / info.fps:>11.2f}{tracked:>11.1f}{body_visibility:>10.2f}{jitter:>11.2f}")

            picks = np.linspace(0, seq.frame_count - 1, 8).astype(int)
            frames = {i: rgb for i, _, rgb in iter_frames(info.path) if i in set(picks)}
            sheet = contact_sheet([draw_skeleton(frames[i], seq.pixels()[i], seq.visibility[i]) for i in picks])
            OUT.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(OUT / f"{clip.stem}_{variant}.jpg"), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))
        print(f"  (standard copy: {info.width}x{info.height} at {info.fps:.0f} fps, {info.duration_s:.1f}s, made in {normalise_ms:.0f} ms)")


if __name__ == "__main__":
    main()
