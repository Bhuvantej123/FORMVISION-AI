"""Crop real footage to a 9:16 clip, the shape a phone held upright films.

The review test uses it to check that a portrait clip keeps its shape from the upload preview through
to the replay. Usage: make_portrait_clip.py source out.mp4 seconds
"""

from __future__ import annotations

import sys

import av

# The person in the source clip stands right of centre.
PERSON_AT = 0.62


def main() -> None:
    source, out, seconds = sys.argv[1], sys.argv[2], float(sys.argv[3])
    with av.open(source) as reader, av.open(out, "w") as writer:
        video = reader.streams.video[0]
        fps = round(float(video.average_rate or 30))
        stream = writer.add_stream("libx264", rate=fps)
        stream.pix_fmt = "yuv420p"
        stream.options = {"crf": "20"}
        size = None
        for frame in reader.decode(video):
            if frame.time is not None and frame.time > seconds:
                break
            image = frame.to_ndarray(format="rgb24")
            height, width = image.shape[:2]
            crop = int(height * 9 / 16) & ~1
            left = max(0, min(width - crop, int(width * PERSON_AT - crop / 2)))
            if size is None:
                size = (crop, height & ~1)
                stream.width, stream.height = size
            cropped = image[: size[1], left : left + crop]
            for packet in stream.encode(av.VideoFrame.from_ndarray(cropped, format="rgb24")):
                writer.mux(packet)
        for packet in stream.encode():
            writer.mux(packet)


if __name__ == "__main__":
    main()
