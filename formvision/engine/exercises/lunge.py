"""Lunge. Side view judges depth and torso. Front view judges knee tracking and pelvis level."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..geometry import angle_from_horizontal, angle_from_vertical, joint_angle
from ..reps import Rep
from .base import ExerciseSpec, Metric, PoseContext, Requirement, RepSignal, Series

_MIN_STANCE = 0.45

_METRICS = (
    Metric("front_knee_bottom", "front_knee", "bottom", "median"),
    Metric("rear_knee_bottom", "rear_knee", "bottom", "median"),
    Metric("torso_lean_bottom", "torso_lean", "bottom", "max"),
    Metric("front_shin_bottom", "front_shin", "bottom", "median"),
    Metric("knee_tracking_bottom", "knee_tracking", "bottom", "median"),
    Metric("pelvis_tilt_bottom", "pelvis_tilt", "bottom", "median"),
)


def _leg_angles(ctx: PoseContext, side: str) -> np.ndarray:
    return joint_angle(ctx.point("hip", side), ctx.point("knee", side), ctx.point("ankle", side))


@dataclass
class LungeSpec(ExerciseSpec):
    id: str = "lunge"
    name: str = "Lunge"
    views: tuple[str, ...] = ("side", "front")
    requirements: tuple[Requirement, ...] = (
        Requirement(("hip", "knee", "ankle"), "hips, knees and ankles"),
    )
    metrics: tuple[Metric, ...] = _METRICS
    camera_guide: str = (
        "Film from the side at hip height, about 3 m away, leaving room for your stride. "
        "Keep your whole body in frame."
    )

    def build_series(self, ctx: PoseContext, view: str) -> dict[str, Series]:
        left_knee, right_knee = _leg_angles(ctx, "left"), _leg_angles(ctx, "right")
        left_conf = ctx.confidence("hip", "knee", "ankle", side="left")
        right_conf = ctx.confidence("hip", "knee", "ankle", side="right")

        # At the bottom of a lunge the front knee sits higher in the image than the rear knee.
        left_is_front = ctx.point("knee", "left")[:, 1] <= ctx.point("knee", "right")[:, 1]
        pick = lambda left, right: np.where(left_is_front, left, right)  # noqa: E731
        pick_rear = lambda left, right: np.where(left_is_front, right, left)  # noqa: E731

        front_knee_xy = pick(ctx.point("knee", "left").T, ctx.point("knee", "right").T).T
        front_ankle_xy = pick(ctx.point("ankle", "left").T, ctx.point("ankle", "right").T).T
        front_hip_xy = pick(ctx.point("hip", "left").T, ctx.point("hip", "right").T).T

        # Sideways knee drift from the straight hip-to-ankle line, as a share of that line.
        line = front_ankle_xy - front_hip_xy
        with np.errstate(invalid="ignore", divide="ignore"):
            t = (front_knee_xy[:, 1] - front_hip_xy[:, 1]) / line[:, 1]
            drift = np.abs(front_knee_xy[:, 0] - (front_hip_xy[:, 0] + t * line[:, 0])) / np.linalg.norm(line, axis=1)

        stance = np.abs(ctx.point("ankle", "left")[:, 0] - ctx.point("ankle", "right")[:, 0]) / ctx.leg_length()
        both = np.minimum(left_conf, right_conf)
        return {
            "front_knee": Series(pick(left_knee, right_knee), pick(left_conf, right_conf)),
            "rear_knee": Series(pick_rear(left_knee, right_knee), pick_rear(left_conf, right_conf)),
            "lead_knee": Series(np.minimum(left_knee, right_knee), both),
            "torso_lean": ctx.tilt_from_vertical("shoulder", "hip"),
            "front_shin": Series(angle_from_vertical(front_knee_xy, front_ankle_xy), pick(left_conf, right_conf)),
            "knee_tracking": Series(drift, pick(left_conf, right_conf), "leg lengths"),
            "pelvis_tilt": Series(angle_from_horizontal(ctx.point("hip", "left"), ctx.point("hip", "right")), ctx.both_confidence("hip")),
            "stance": Series(stance, ctx.both_confidence("ankle"), "leg lengths"),
            "hip_height": Series(-ctx.midpoint("hip")[:, 1] / ctx.leg_length(), ctx.both_confidence("hip"), "leg lengths"),
        }

    def rep_signal(self, ctx: PoseContext, series: dict[str, Series], view: str) -> RepSignal:
        if view == "side":
            return RepSignal(series["lead_knee"].values, 25.0, "lead_knee")
        return RepSignal(series["hip_height"].values, 0.08, None)

    def plausibility(self, ctx: PoseContext, series: dict[str, Series], reps: list[Rep], view: str) -> str | None:
        if view != "side" or not reps:
            return None
        stance = np.nanmedian([series["stance"].values[rep.bottom] for rep in reps])
        if stance < _MIN_STANCE:
            return "The feet stay close together at the bottom, which looks more like a squat than a lunge."
        return None

    def photo_phase(self, ctx: PoseContext, series: dict[str, Series], view: str) -> str:
        angle = series["lead_knee"].values[0] if view == "side" else ctx.world_angle("hip", "knee", "ankle")[0]
        if angle <= 125:
            return "bottom"
        return "top" if angle >= 155 else "transition"
