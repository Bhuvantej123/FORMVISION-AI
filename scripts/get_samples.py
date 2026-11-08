"""Fetch the freely licensed Wikimedia Commons clips used by the footage tests."""

from __future__ import annotations

import time
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "samples" / "commons"
CLIPS = {
    "squat_demo.webm": "Squat - exercise demonstration video.webm",
    "squat_frontal_raise.webm": "Squat and Frontal Raise.webm",
    "pushup_interval.webm": "Interval Push-ups.webm",
    "lunge_forward.webm": "Forward lunge training.webm",
    "plank_group.webm": "Naval Station Rota Navy 250 Plank Challenge (986473).webm",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, title in CLIPS.items():
        target = OUT / name
        if target.exists():
            continue
        url = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(title)
        request = urllib.request.Request(url, headers={"User-Agent": "FormVisionDev/0.1"})
        print(f"Downloading {title}")
        with urllib.request.urlopen(request) as response:
            target.write_bytes(response.read())
        time.sleep(8)  # Commons rate-limits rapid downloads.


if __name__ == "__main__":
    main()
