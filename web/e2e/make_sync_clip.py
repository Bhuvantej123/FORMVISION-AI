"""Write a test clip whose frames identify themselves: a bright bar moves 4 pixels per frame.

The sync test reads the bar's position from what the browser actually decodes, which proves the
frame shown matches the frame the overlay would draw. Usage: make_sync_clip.py out.mp4 [frames]
"""

from __future__ import annotations

import sys

import av
import numpy as np

WIDTH, HEIGHT, FPS = 640, 120, 30
STEP, BAR = 4, 12


def main() -> None:
    out, frames = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 150
    with av.open(out, "w") as container:
        stream = container.add_stream("libx264", rate=FPS)
        stream.width, stream.height, stream.pix_fmt = WIDTH, HEIGHT, "yuv420p"
        stream.options = {"crf": "12"}
        for index in range(frames):
            image = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
            left = index * STEP
            image[:, left:left + BAR] = 255
            for packet in stream.encode(av.VideoFrame.from_ndarray(image, format="rgb24")):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)


if __name__ == "__main__":
    main()
