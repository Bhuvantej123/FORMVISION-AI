"""Server-side overlays for command-line debugging and report figures.

The product UI draws its overlay in the browser from the analysis result.
"""

from __future__ import annotations

from pathlib import Path

import av
import cv2
import numpy as np

from ..schemas import PoseTrack
from .landmarks import SKELETON_EDGES
from .media import iter_frames

_BONE = (80, 220, 255)
_LOW_CONFIDENCE = (255, 110, 90)
_JOINT = (255, 255, 255)


def draw_skeleton(rgb: np.ndarray, xy: np.ndarray, visibility: np.ndarray, *, min_visibility: float = 0.5) -> np.ndarray:
    """Return a copy with bones drawn. Low-confidence bones are shown in a warning colour."""
    canvas = rgb.copy()
    if np.isnan(xy[0, 0]):
        return canvas
    thickness = max(2, canvas.shape[1] // 300)
    points = np.nan_to_num(xy).astype(int)
    for a, b in SKELETON_EDGES:
        colour = _BONE if min(visibility[a], visibility[b]) >= min_visibility else _LOW_CONFIDENCE
        cv2.line(canvas, tuple(int(v) for v in points[a]), tuple(int(v) for v in points[b]), colour, thickness, cv2.LINE_AA)
    for a in {i for edge in SKELETON_EDGES for i in edge}:
        cv2.circle(canvas, tuple(int(v) for v in points[a]), thickness + 1, _JOINT, -1, cv2.LINE_AA)
    return canvas


def render_overlay_video(video: Path, track: PoseTrack, out: Path) -> Path:
    """Burn the skeleton into a browser-playable copy, for the temporary test interface only."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(out), "w", options={"movflags": "+faststart"}) as output:
        stream = None
        for index, _, rgb in iter_frames(video):
            if stream is None:
                stream = output.add_stream("libx264", rate=int(round(track.fps)))
                stream.width, stream.height = rgb.shape[1], rgb.shape[0]
                stream.pix_fmt = "yuv420p"
                stream.options = {"crf": "26", "preset": "veryfast"}
            frame_data = track.frames[index] if index < len(track.frames) else None
            if frame_data is not None:
                flat = np.array(frame_data).reshape(-1, 3)
                rgb = draw_skeleton(rgb, flat[:, :2] * [rgb.shape[1], rgb.shape[0]], flat[:, 2])
            for packet in stream.encode(av.VideoFrame.from_ndarray(np.ascontiguousarray(rgb), format="rgb24")):
                output.mux(packet)
        if stream is not None:
            for packet in stream.encode():
                output.mux(packet)
    return out


def draw_frame_from_track(rgb: np.ndarray, track: PoseTrack, index: int) -> np.ndarray:
    frame_data = track.frames[index] if index < len(track.frames) else None
    if frame_data is None:
        return rgb
    flat = np.array(frame_data).reshape(-1, 3)
    return draw_skeleton(rgb, flat[:, :2] * [rgb.shape[1], rgb.shape[0]], flat[:, 2])


def contact_sheet(images: list[np.ndarray], *, columns: int = 4, cell_width: int = 360) -> np.ndarray:
    """Tile images into one sheet for quick visual review."""
    cells = []
    for image in images:
        height = int(image.shape[0] * cell_width / image.shape[1])
        cells.append(cv2.resize(image, (cell_width, height), interpolation=cv2.INTER_AREA))
    cell_height = max(cell.shape[0] for cell in cells)
    padded = [cv2.copyMakeBorder(c, 0, cell_height - c.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(0, 0, 0)) for c in cells]
    while len(padded) % columns:
        padded.append(np.zeros_like(padded[0]))
    rows = [np.hstack(padded[i:i + columns]) for i in range(0, len(padded), columns)]
    return np.vstack(rows)
