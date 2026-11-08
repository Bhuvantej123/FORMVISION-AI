"""Angle and alignment maths on arrays of (x, y) points. Image y points downward."""

from __future__ import annotations

import numpy as np


def joint_angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Angle at b in degrees (0 to 180) between segments b-a and b-c."""
    ba, bc = a - b, c - b
    cross = ba[..., 0] * bc[..., 1] - ba[..., 1] * bc[..., 0]
    dot = (ba * bc).sum(axis=-1)
    return np.degrees(np.abs(np.arctan2(cross, dot)))


def angle_from_vertical(top: np.ndarray, bottom: np.ndarray) -> np.ndarray:
    """Tilt in degrees of the top-to-bottom segment. 0 means top is directly above bottom."""
    delta = bottom - top
    return np.degrees(np.abs(np.arctan2(delta[..., 0], delta[..., 1])))


def angle_from_horizontal(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Acute angle in degrees between segment a-b and the horizontal (0 to 90)."""
    delta = b - a
    return np.degrees(np.arctan2(np.abs(delta[..., 1]), np.abs(delta[..., 0])))


def signed_line_deviation(a: np.ndarray, mid: np.ndarray, c: np.ndarray) -> np.ndarray:
    """How far a-mid-c bends from straight, in degrees. Positive when mid sags below line a-c."""
    bend = 180.0 - joint_angle(a, mid, c)
    line = c - a
    with np.errstate(invalid="ignore", divide="ignore"):
        t = ((mid - a) * line).sum(axis=-1) / (line * line).sum(axis=-1)
    line_y = a[..., 1] + t * line[..., 1]
    return bend * np.where(mid[..., 1] >= line_y, 1.0, -1.0)


def segment_length(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.linalg.norm(a - b, axis=-1)
