"""Fetch the freely licensed clips used by the footage tests.

Wikimedia Commons clips go to data/samples/commons, Pexels clips (Pexels licence: free use,
no attribution required) to data/samples/pexels. Neither is committed.
"""

from __future__ import annotations

import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data" / "samples"
USER_AGENT = {"User-Agent": "FormVisionDev/0.1"}

COMMONS = {
    "squat_demo.webm": "Squat - exercise demonstration video.webm",
    "squat_frontal_raise.webm": "Squat and Frontal Raise.webm",
    "pushup_interval.webm": "Interval Push-ups.webm",
    "lunge_forward.webm": "Forward lunge training.webm",
    "plank_group.webm": "Naval Station Rota Navy 250 Plank Challenge (986473).webm",
}

# Pexels video id -> local name. Side-view planks, one person, whole body in frame.
PEXELS = {
    6286164: "plank_side_6286164.mp4",
    6023273: "plank_side_6023273.mp4",
    6525496: "plank_side_6525496.mp4",
    6151146: "plank_side_straight_6151146.mp4",
    7801972: "plank_side_7801972.mp4",
}


def fetch(url: str, target: Path) -> None:
    request = urllib.request.Request(url, headers=USER_AGENT)
    with urllib.request.urlopen(request) as response:
        target.write_bytes(response.read())
    print(f"  {target.name}: {target.stat().st_size / 1e6:.1f} MB")


def main() -> None:
    commons = ROOT / "commons"
    commons.mkdir(parents=True, exist_ok=True)
    for name, title in COMMONS.items():
        if (commons / name).exists():
            continue
        print(f"Downloading {title}")
        fetch("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(title), commons / name)
        time.sleep(8)  # Commons rate-limits rapid downloads.

    pexels = ROOT / "pexels"
    pexels.mkdir(parents=True, exist_ok=True)
    for video_id, name in PEXELS.items():
        if (pexels / name).exists():
            continue
        print(f"Downloading Pexels {video_id}")
        for width in (1280, 960):  # About 720p is plenty; not every clip has a 1280-wide copy.
            try:
                fetch(f"https://www.pexels.com/download/video/{video_id}/?w={width}", pexels / name)
                break
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
        time.sleep(2)


if __name__ == "__main__":
    main()
