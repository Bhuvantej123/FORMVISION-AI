"""Download the pose model used by the engine. Models are large, so they stay out of Git."""

from __future__ import annotations

import urllib.request
from pathlib import Path

BASE = "https://storage.googleapis.com/mediapipe-models/pose_landmarker"
MODELS = Path(__file__).resolve().parents[1] / "models"


def main(variants: tuple[str, ...] = ("full",)) -> None:
    MODELS.mkdir(exist_ok=True)
    for variant in variants:
        target = MODELS / f"pose_landmarker_{variant}.task"
        if target.exists():
            print(f"Already present: {target.name}")
            continue
        url = f"{BASE}/pose_landmarker_{variant}/float16/latest/pose_landmarker_{variant}.task"
        print(f"Downloading {url}")
        urllib.request.urlretrieve(url, target)


if __name__ == "__main__":
    main()
