"""Export real human movement as small assets for the frontend's decorative motion friezes.

Runs the engine's pose model on freely licensed Wikimedia Commons clips and keeps one looping rep
as joint coordinates only. No image data is kept. Credits are written to NOTICE.md beside the files.

These assets are decoration and setup diagrams. They are never shown as anyone's results.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy.signal import savgol_filter

from formvision.engine.landmarks import LM
from formvision.engine.media import iter_frames, normalise_video
from formvision.engine.pose import MediaPipeBackend
from formvision.engine.signals import clean_pose

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples" / "commons"
OUT = ROOT / "web" / "src" / "assets" / "motion"
QA = ROOT / "data" / "qa"
OUTPUT_FPS = 20

JOINT_NAMES = (
    "NOSE", "LEFT_SHOULDER", "RIGHT_SHOULDER", "LEFT_ELBOW", "RIGHT_ELBOW", "LEFT_WRIST", "RIGHT_WRIST",
    "LEFT_HIP", "RIGHT_HIP", "LEFT_KNEE", "RIGHT_KNEE", "LEFT_ANKLE", "RIGHT_ANKLE", "LEFT_FOOT", "RIGHT_FOOT",
)
_INDEX = {name: i for i, name in enumerate(JOINT_NAMES)}
BONES = [
    (_INDEX[a], _INDEX[b]) for a, b in (
        ("LEFT_SHOULDER", "RIGHT_SHOULDER"), ("LEFT_HIP", "RIGHT_HIP"),
        ("LEFT_SHOULDER", "LEFT_HIP"), ("RIGHT_SHOULDER", "RIGHT_HIP"),
        ("LEFT_SHOULDER", "LEFT_ELBOW"), ("LEFT_ELBOW", "LEFT_WRIST"),
        ("RIGHT_SHOULDER", "RIGHT_ELBOW"), ("RIGHT_ELBOW", "RIGHT_WRIST"),
        ("LEFT_HIP", "LEFT_KNEE"), ("LEFT_KNEE", "LEFT_ANKLE"), ("LEFT_ANKLE", "LEFT_FOOT"),
        ("RIGHT_HIP", "RIGHT_KNEE"), ("RIGHT_KNEE", "RIGHT_ANKLE"), ("RIGHT_ANKLE", "RIGHT_FOOT"),
    )
]


@dataclass(frozen=True)
class Source:
    clip: str
    start_s: float
    seconds: float
    title: str
    author: str
    licence: str


SOURCES = {
    "squat": Source("squat_frontal_raise.webm", 12.4, 4.1, "Squat and Frontal Raise", "Taco Fleur", "CC BY-SA 4.0"),
    "pushup": Source("pushup_interval.webm", 5.2, 3.1, "Interval Push-ups", "Taco Fleur", "CC BY-SA 4.0"),
    "plank": Source("pushup_interval.webm", 9.0, 3.5, "Interval Push-ups", "Taco Fleur", "CC BY-SA 4.0"),
    "lunge": Source("lunge_forward.webm", 43.7, 2.3, "Forward lunge training", "Skhulile Mthiyane", "CC BY-SA 4.0"),
}


def extract(name: str, source: Source, backend: MediaPipeBackend) -> dict:
    video = normalise_video(SAMPLES / source.clip, QA / "motion" / f"{name}.mp4", start_s=source.start_s, max_duration_s=source.seconds)
    pose = clean_pose(backend.process_frames(iter_frames(video.path)))
    if not pose.detected.mean() > 0.98:
        raise SystemExit(f"{name}: tracking too poor to use ({pose.detected.mean():.0%})")

    points = np.stack([pose.xy[:, LM[n] if n != "LEFT_FOOT" and n != "RIGHT_FOOT" else (LM.LEFT_FOOT if n == "LEFT_FOOT" else LM.RIGHT_FOOT)] for n in JOINT_NAMES], axis=1)

    # Face right, so the time trail can step away to the left.
    toes_ahead = float(np.mean(points[:, _INDEX["LEFT_FOOT"], 0] - points[:, _INDEX["LEFT_ANKLE"], 0]))
    if toes_ahead < 0:
        points = points.copy()
        points[:, :, 0] = -points[:, :, 0]

    # One standing height is one unit, with the ground at y = 0 and y pointing up.
    ankles = (points[:, _INDEX["LEFT_ANKLE"]] + points[:, _INDEX["RIGHT_ANKLE"]]) / 2
    ground_x, ground_y = float(np.median(ankles[:, 0])), float(np.percentile(points[:, :, 1], 99))
    limb = np.linalg.norm(points[:, _INDEX["LEFT_SHOULDER"]] - points[:, _INDEX["LEFT_HIP"]], axis=1) \
        + np.linalg.norm(points[:, _INDEX["LEFT_HIP"]] - points[:, _INDEX["LEFT_KNEE"]], axis=1) \
        + np.linalg.norm(points[:, _INDEX["LEFT_KNEE"]] - points[:, _INDEX["LEFT_ANKLE"]], axis=1)
    height = float(np.percentile(limb, 90)) * 1.22  # Shoulder-to-ankle along the limbs, plus the head
    points = np.stack(((points[:, :, 0] - ground_x) / height, (ground_y - points[:, :, 1]) / height), axis=2)

    # Resample, smooth, and blend the end into the start so the loop has no visible jump.
    times = np.arange(len(points)) / pose.fps
    new_times = np.arange(0.0, times[-1], 1.0 / OUTPUT_FPS)
    resampled = np.empty((len(new_times), points.shape[1], 2))
    for joint in range(points.shape[1]):
        for axis in range(2):
            resampled[:, joint, axis] = np.interp(new_times, times, points[:, joint, axis])
    resampled = savgol_filter(resampled, 9, 2, axis=0)
    blend = min(8, len(resampled) // 4)
    for i in range(blend):
        weight = (i + 1) / (blend + 1)
        resampled[-blend + i] = (1 - weight) * resampled[-blend + i] + weight * resampled[i]

    return {
        "fps": OUTPUT_FPS,
        "joints": [n.lower() for n in JOINT_NAMES],
        "bones": BONES,
        "frames": [[round(float(v), 3) for v in frame.ravel()] for frame in resampled],
    }


def quality_sheet(assets: dict[str, dict]) -> Path:
    """Draw each asset as a frieze, so it can be checked by eye before use."""
    rows = []
    for name, asset in assets.items():
        canvas = np.full((300, 1500, 3), (90, 30, 10), dtype=np.uint8)
        frames = np.array(asset["frames"]).reshape(len(asset["frames"]), -1, 2)
        for k, index in enumerate(np.linspace(0, len(frames) - 1, 14).astype(int)):
            origin = np.array([70 + k * 100, 280])
            for a, b in asset["bones"]:
                pa = origin + frames[index, a] * [230, -230]
                pb = origin + frames[index, b] * [230, -230]
                cv2.line(canvas, tuple(int(v) for v in pa), tuple(int(v) for v in pb), (255, 255, 255), 1, cv2.LINE_AA)
        cv2.putText(canvas, name, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        rows.append(canvas)
    QA.mkdir(parents=True, exist_ok=True)
    path = QA / "motion_assets.jpg"
    cv2.imwrite(str(path), np.vstack(rows))
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", default=list(SOURCES))
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    backend = MediaPipeBackend()
    assets = {}
    for name in args.only:
        assets[name] = extract(name, SOURCES[name], backend)
        target = OUT / f"{name}.json"
        target.write_text(json.dumps(assets[name], separators=(",", ":")), encoding="utf-8")
        print(f"{name}: {len(assets[name]['frames'])} frames, {target.stat().st_size / 1024:.1f} KB")

    lines = [
        "# Motion data credits",
        "",
        "Joint coordinates extracted with this project's pose engine. No image data is included. Used only for decorative motion and setup diagrams, never as anyone's results.",
        "",
    ]
    seen = set()
    for source in SOURCES.values():
        if source.title not in seen:
            seen.add(source.title)
            lines.append(f"- \"{source.title}\" by {source.author}, Wikimedia Commons, {source.licence}.")
    lines += ["", "These data files are shared under the same licences.", ""]
    (OUT / "NOTICE.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Quality sheet: {quality_sheet(assets)}")


if __name__ == "__main__":
    main()
