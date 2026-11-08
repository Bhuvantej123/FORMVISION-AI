"""Turn raw per-frame landmarks into clean signals: fix label swaps, fill short gaps, smooth."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import savgol_filter

from .landmarks import LEFT_RIGHT_PAIRS, LM
from .pose import PoseSequence

_MAX_GAP_S = 0.33
_SMOOTH_WINDOW_S = 0.23
_ARM_PAIRS = [pair for pair in LEFT_RIGHT_PAIRS if 11 <= pair[0] <= 22]
_LEG_PAIRS = [pair for pair in LEFT_RIGHT_PAIRS if pair[0] >= 23]


@dataclass
class CleanPose:
    xy: np.ndarray  # (T, 33, 2) in pixels
    visibility: np.ndarray  # (T, 33)
    world: np.ndarray  # (T, 33, 3) in metres
    timestamps_ms: np.ndarray
    detected: np.ndarray  # (T,) true where the model really found a person
    fps: float
    width: int
    height: int

    @property
    def frame_count(self) -> int:
        return len(self.timestamps_ms)


def fix_left_right_swaps(xy: np.ndarray, visibility: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Undo frames where the model exchanged left and right limbs, common in side views.

    A limb group is swapped back when crossing the labels explains its motion from the
    previous frame far better than keeping them.
    """
    xy, visibility = xy.copy(), visibility.copy()
    torso = np.linalg.norm(xy[:, LM.LEFT_SHOULDER] - xy[:, LM.LEFT_HIP], axis=1)
    for pairs in (_ARM_PAIRS, _LEG_PAIRS):
        left = [p[0] for p in pairs]
        right = [p[1] for p in pairs]
        previous: tuple[np.ndarray, np.ndarray] | None = None
        for t in range(len(xy)):
            if np.isnan(xy[t, left[0], 0]):
                continue
            if previous is not None:
                keep = (
                    np.linalg.norm(xy[t, left] - previous[0], axis=1).mean()
                    + np.linalg.norm(xy[t, right] - previous[1], axis=1).mean()
                )
                cross = (
                    np.linalg.norm(xy[t, left] - previous[1], axis=1).mean()
                    + np.linalg.norm(xy[t, right] - previous[0], axis=1).mean()
                )
                if cross < 0.5 * keep and keep > 0.1 * torso[t]:
                    xy[t, left + right] = xy[t, right + left]
                    visibility[t, left + right] = visibility[t, right + left]
            previous = (xy[t, left].copy(), xy[t, right].copy())
    return xy, visibility


def _fill_short_gaps(values: np.ndarray, max_gap: int) -> np.ndarray:
    """Linearly interpolate NaN runs up to max_gap long along the first axis of a 1-D series."""
    filled = values.copy()
    missing = np.isnan(filled)
    if not missing.any() or missing.all():
        return filled
    indices = np.arange(len(filled))
    interpolated = np.interp(indices, indices[~missing], filled[~missing])
    start = None
    for i in range(len(filled) + 1):
        is_missing = i < len(filled) and missing[i]
        if is_missing and start is None:
            start = i
        elif not is_missing and start is not None:
            at_edge = start == 0 or i == len(filled)
            if i - start <= max_gap and not at_edge:
                filled[start:i] = interpolated[start:i]
            start = None
    return filled


def _smooth(values: np.ndarray, window: int) -> np.ndarray:
    """Savitzky-Golay smoothing on each unbroken run, preserving peaks better than averaging."""
    smoothed = values.copy()
    valid = ~np.isnan(values)
    edges = np.flatnonzero(np.diff(np.concatenate(([0], valid.astype(int), [0]))))
    for start, stop in zip(edges[::2], edges[1::2]):
        if stop - start >= window:
            smoothed[start:stop] = savgol_filter(values[start:stop], window, 2)
    return smoothed


def clean_pose(sequence: PoseSequence) -> CleanPose:
    xy = sequence.pixels()
    visibility = sequence.visibility.copy()
    detected = sequence.detected.copy()
    if sequence.frame_count == 1:
        return CleanPose(xy, visibility, sequence.world.copy(), sequence.timestamps_ms, detected, 0.0, sequence.width, sequence.height)

    # Use the whole span. One rounded millisecond step reads 30 fps as 30.3, which would drift
    # the overlay about 9 frames out of sync over a 30-second clip.
    span_ms = float(sequence.timestamps_ms[-1] - sequence.timestamps_ms[0])
    fps = round(1000.0 * (sequence.frame_count - 1) / span_ms, 2) if span_ms > 0 else 30.0
    xy, visibility = fix_left_right_swaps(xy, visibility)
    world = sequence.world.copy()

    max_gap = int(round(_MAX_GAP_S * fps))
    window = max(5, int(round(_SMOOTH_WINDOW_S * fps)) | 1)
    for landmark in range(xy.shape[1]):
        for axis in range(2):
            xy[:, landmark, axis] = _smooth(_fill_short_gaps(xy[:, landmark, axis], max_gap), window)
        for axis in range(3):
            world[:, landmark, axis] = _smooth(_fill_short_gaps(world[:, landmark, axis], max_gap), window)
    return CleanPose(xy, visibility, world, sequence.timestamps_ms, detected, fps, sequence.width, sequence.height)
