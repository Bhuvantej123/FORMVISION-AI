"""Push-up. Side view judges depth, lockout and the hip line."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..reps import Rep
from .base import ExerciseSpec, Metric, PoseContext, Requirement, RepSignal, Series

_MAX_BODY_INCLINE = 40.0

_METRICS = (
    Metric("elbow_angle_bottom", "elbow_angle", "bottom", "min"),
    Metric("elbow_angle_top", "elbow_angle", "top", "max"),
    Metric("hip_sag_max", "hip_sag", "rep", "max"),
    Metric("hip_pike_max", "hip_pike", "rep", "max"),
    Metric("elbow_symmetry_bottom", "elbow_symmetry", "bottom", "median"),
)


@dataclass
class PushUpSpec(ExerciseSpec):
    id: str = "pushup"
    name: str = "Push-up"
    views: tuple[str, ...] = ("side", "front")
    requirements: tuple[Requirement, ...] = (
        Requirement(("shoulder", "elbow", "wrist"), "shoulders, elbows and wrists"),
        Requirement(("hip", "ankle"), "hips and ankles"),
    )
    metrics: tuple[Metric, ...] = _METRICS
    camera_guide: str = (
        "Place the camera on the floor at your side, about 2 to 3 m away, "
        "so your whole body from head to feet is in frame."
    )

    def build_series(self, ctx: PoseContext, view: str) -> dict[str, Series]:
        bend = ctx.bend("shoulder", "hip", "ankle")
        left = ctx.angle("shoulder", "elbow", "wrist", "left")
        right = ctx.angle("shoulder", "elbow", "wrist", "right")
        return {
            "elbow_angle": ctx.angle("shoulder", "elbow", "wrist"),
            "hip_sag": bend,
            "hip_pike": Series(-bend.values, bend.confidence),
            "body_incline": ctx.incline("shoulder", "ankle"),
            "elbow_symmetry": Series(np.abs(left.values - right.values), np.minimum(left.confidence, right.confidence)),
            "shoulder_height": Series(-ctx.midpoint("shoulder")[:, 1] / ctx.leg_length(), ctx.both_confidence("shoulder"), "leg lengths"),
        }

    def active_mask(self, ctx: PoseContext, series: dict[str, Series]) -> np.ndarray:
        # Standing up between sets must not count as push-up movement.
        return series["body_incline"].values <= _MAX_BODY_INCLINE

    def rep_signal(self, ctx: PoseContext, series: dict[str, Series], view: str) -> RepSignal:
        if view == "side":
            return RepSignal(series["elbow_angle"].values, 30.0, "elbow_angle")
        return RepSignal(series["shoulder_height"].values, 0.08, None)

    def plausibility(self, ctx: PoseContext, series: dict[str, Series], reps: list[Rep], view: str) -> str | None:
        if view != "side":
            return None  # A foreshortened body cannot be judged for horizontal position.
        incline = series["body_incline"].values
        share = np.nanmean(incline <= _MAX_BODY_INCLINE) if np.isfinite(incline).any() else 0.0
        if share < 0.3:
            return "The body is not horizontal for most of the clip, which does not match a floor push-up."
        return None

    def photo_phase(self, ctx: PoseContext, series: dict[str, Series], view: str) -> str:
        angle = series["elbow_angle"].values[0]
        if angle <= 115:
            return "bottom"
        return "top" if angle >= 150 else "transition"
