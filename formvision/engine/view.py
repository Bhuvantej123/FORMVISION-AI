"""Work out which way the person faces the camera, so only valid checks run."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .geometry import segment_length
from .landmarks import LM
from .signals import CleanPose

SIDE_BELOW = 0.42
FRONT_ABOVE = 0.62


@dataclass(frozen=True)
class ViewResult:
    kind: str  # "side", "front" (front or back), "oblique" or "unknown"
    width_ratio: float | None


def detect_view(pose: CleanPose) -> ViewResult:
    """Compare apparent shoulder and hip width with torso length.

    Facing the camera shows the full width of the body. Side-on, that width nearly vanishes.
    """
    xy = pose.xy
    shoulders = segment_length(xy[:, LM.LEFT_SHOULDER], xy[:, LM.RIGHT_SHOULDER])
    hips = segment_length(xy[:, LM.LEFT_HIP], xy[:, LM.RIGHT_HIP])
    mid_shoulder = (xy[:, LM.LEFT_SHOULDER] + xy[:, LM.RIGHT_SHOULDER]) / 2
    mid_hip = (xy[:, LM.LEFT_HIP] + xy[:, LM.RIGHT_HIP]) / 2
    with np.errstate(invalid="ignore", divide="ignore"):
        ratios = (shoulders + hips) / 2 / segment_length(mid_shoulder, mid_hip)
    ratios = ratios[np.isfinite(ratios)]
    if len(ratios) == 0:
        return ViewResult("unknown", None)
    ratio = float(np.median(ratios))
    if ratio < SIDE_BELOW:
        kind = "side"
    elif ratio > FRONT_ABOVE:
        kind = "front"
    else:
        kind = "oblique"
    return ViewResult(kind, round(ratio, 3))
