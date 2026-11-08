"""Make a one-image review of an analysis, to check it against what really happens in the clip.

Shows the rep signal with detected reps shaded, above skeleton overlays at each rep's bottom.

Usage: python scripts/review_clip.py clip --exercise squat [--series knee_angle]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from formvision.cli import print_summary
from formvision.engine.media import iter_frames
from formvision.engine.pipeline import analyse_video
from formvision.engine.render import contact_sheet, draw_skeleton

OUT = Path("data/review")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("clip", type=Path)
    parser.add_argument("--exercise", required=True)
    parser.add_argument("--series", nargs="+", default=None)
    args = parser.parse_args()

    result, video = analyse_video(args.clip, args.exercise, include_track=True)
    print_summary(result)
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"{args.clip.stem}_{args.exercise}"

    wanted_ms = [rep.bottom_ms for rep in result.reps][:8]
    if result.hold:
        wanted_ms = list(np.linspace(result.hold.start_ms, result.hold.end_ms, 4).astype(int))
    if not wanted_ms and result.quality.duration_s:
        wanted_ms = list(np.linspace(0, result.quality.duration_s * 1000 - 100, 8).astype(int))
    fps = result.quality.fps
    wanted = {int(round(ms / 1000 * fps)) for ms in wanted_ms}
    images = []
    for index, _, rgb in iter_frames(video):
        if index in wanted:
            if result.pose_track and result.pose_track.frames[index]:
                flat = np.array(result.pose_track.frames[index]).reshape(33, 3)
                xy = flat[:, :2] * [rgb.shape[1], rgb.shape[0]]
                rgb = draw_skeleton(rgb, xy, flat[:, 2])
            images.append(rgb)
    if images:
        sheet = contact_sheet(images)
        cv2.imwrite(str(OUT / f"{name}_frames.jpg"), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))

    if result.series:
        names = args.series or [s for s in result.series.series if result.series.units[s] == "deg"][:3]
        t = np.array(result.series.timestamps_ms) / 1000
        figure, axis = plt.subplots(figsize=(11, 2.6))
        for series_name in names:
            axis.plot(t, np.array(result.series.series[series_name], dtype=float), label=series_name, linewidth=1)
        for rep in result.reps:
            axis.axvspan(rep.start_ms / 1000, rep.end_ms / 1000, alpha=0.15, color="tab:green")
            axis.axvline(rep.bottom_ms / 1000, color="tab:red", linewidth=0.6)
        if result.hold:
            axis.axvspan(result.hold.start_ms / 1000, result.hold.end_ms / 1000, alpha=0.15, color="tab:green")
        axis.set_xlabel("seconds")
        axis.legend(loc="upper right", fontsize=7)
        figure.tight_layout()
        figure.savefig(OUT / f"{name}_signal.png", dpi=80)
        plt.close(figure)


if __name__ == "__main__":
    main()
