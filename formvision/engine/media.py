"""Video and image input.

Every uploaded video is converted once to a standard copy: upright, H.264, constant
frame rate, capped size. The engine analyses that same file and the browser plays it,
so landmark timestamps match playback exactly.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import av
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


class MediaError(Exception):
    """The file could not be read. The message is safe to show to the user."""


@dataclass(frozen=True)
class VideoInfo:
    path: Path
    width: int
    height: int
    fps: float
    frame_count: int

    @property
    def duration_s(self) -> float:
        return self.frame_count / self.fps if self.fps else 0.0


def _fit_size(width: int, height: int, max_long_edge: int) -> tuple[int, int]:
    """Scale to fit the long edge and round to even numbers, as H.264 requires."""
    scale = min(1.0, max_long_edge / max(width, height))
    return (max(2, int(width * scale)) & ~1, max(2, int(height * scale)) & ~1)


def apply_rotation(rgb: np.ndarray, rotation_deg: float) -> np.ndarray:
    """Apply a stream's display rotation (FFmpeg convention: counter-clockwise degrees)."""
    quarter_turns = round(rotation_deg / 90) % 4
    return np.rot90(rgb, k=quarter_turns) if quarter_turns else rgb


def normalise_video(
    src: str | Path,
    dst: str | Path,
    *,
    max_long_edge: int = 1280,
    max_fps: float = 30.0,
    max_duration_s: float | None = None,
    start_s: float = 0.0,
) -> VideoInfo:
    """Convert any readable video to the standard copy and return its properties."""
    src, dst = Path(src), Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        container = av.open(str(src))
    except (av.error.FFmpegError, OSError) as exc:
        raise MediaError(f"This file could not be opened as a video: {src.name}") from exc

    with container:
        if not container.streams.video:
            raise MediaError(f"No video track was found in {src.name}.")
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"
        source_fps = float(stream.average_rate or 30.0)
        fps = min(max_fps, round(source_fps) or 30.0)
        frame_period = 1.0 / fps

        output: av.container.OutputContainer | None = None
        out_stream = None
        size: tuple[int, int] = (0, 0)
        written = 0
        next_output_time = 0.0
        last_time = start_s

        try:
            for frame in container.decode(stream):
                t = float(frame.time) if frame.time is not None else last_time + 1.0 / source_fps
                last_time = t
                if t < start_s:
                    continue
                t -= start_s
                if max_duration_s is not None and t > max_duration_s:
                    break
                if next_output_time > t:  # Source runs faster than the output rate.
                    continue

                rgb = apply_rotation(frame.to_ndarray(format="rgb24"), float(frame.rotation or 0))
                if output is None:
                    height, width = rgb.shape[:2]
                    size = _fit_size(width, height, max_long_edge)
                    output = av.open(str(dst), "w", options={"movflags": "+faststart"})
                    out_stream = output.add_stream("libx264", rate=int(fps))
                    out_stream.width, out_stream.height = size
                    out_stream.pix_fmt = "yuv420p"
                    out_stream.options = {"crf": "23", "preset": "veryfast"}
                if rgb.shape[1] != size[0] or rgb.shape[0] != size[1]:
                    rgb = cv2.resize(rgb, size, interpolation=cv2.INTER_AREA)
                out_frame = av.VideoFrame.from_ndarray(rgb.copy(), format="rgb24")

                # Repeat frames across gaps so variable-rate sources become constant-rate.
                while next_output_time <= t:
                    for packet in out_stream.encode(out_frame):
                        output.mux(packet)
                    written += 1
                    next_output_time = written * frame_period
        except av.error.FFmpegError as exc:
            if written == 0:
                raise MediaError(f"The video in {src.name} could not be decoded.") from exc
        finally:
            if output is not None:
                for packet in out_stream.encode():
                    output.mux(packet)
                output.close()

    if written == 0:
        raise MediaError(f"No frames could be read from {src.name}.")
    return VideoInfo(path=dst, width=size[0], height=size[1], fps=float(fps), frame_count=written)


def probe_video(path: str | Path) -> VideoInfo:
    """Read the properties of a standard copy made by normalise_video."""
    path = Path(path)
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        fps = float(stream.average_rate or 30.0)
        count = stream.frames or sum(1 for _ in container.decode(stream))
        return VideoInfo(path=path, width=stream.width, height=stream.height, fps=fps, frame_count=count)


def iter_frames(path: str | Path) -> Iterator[tuple[int, int, np.ndarray]]:
    """Yield (frame index, timestamp in ms, RGB image) from a standard copy."""
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"
        fps = float(stream.average_rate or 30.0)
        for index, frame in enumerate(container.decode(stream)):
            yield index, int(round(index * 1000.0 / fps)), frame.to_ndarray(format="rgb24")


def load_image(path: str | Path, *, max_long_edge: int = 1280) -> np.ndarray:
    """Load a photo as upright RGB, honouring EXIF orientation."""
    path = Path(path)
    try:
        with Image.open(path) as image:
            rgb = np.asarray(ImageOps.exif_transpose(image).convert("RGB"))
    except (UnidentifiedImageError, OSError) as exc:
        raise MediaError(f"This file could not be opened as an image: {path.name}") from exc
    height, width = rgb.shape[:2]
    if max(width, height) > max_long_edge:
        rgb = cv2.resize(rgb, _fit_size(width, height, max_long_edge), interpolation=cv2.INTER_AREA)
    return rgb
