"""Squat. Side view judges depth, torso and heels. Front or back view judges knee tracking."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..reps import Rep
from .base import ExerciseSpec, Metric, PoseContext, Requirement, RepSignal, Series

_METRICS = (
    Metric("knee_angle_bottom", "knee_angle", "bottom", "min"),
    Metric("torso_lean_bottom", "torso_lean", "bottom", "max"),
    Metric("heel_lift_max", "heel_lift", "rep", "max", photo=False),
    Metric("knee_angle_top", "knee_angle", "top", "max"),
    Metric("knee_gap_bottom", "knee_gap", "bottom", "min"),
    Metric("hip_shift_bottom", "hip_shift", "bottom", "max"),
)


@dataclass
class SquatSpec(ExerciseSpec):
    id: str = "squat"
    name: str = "Squat"
    views: tuple[str, ...] = ("side", "front")
    requirements: tuple[Requirement, ...] = (
        Requirement(("hip", "knee", "ankle"), "hips, knees and ankles"),
    )
    metrics: tuple[Metric, ...] = _METRICS
    camera_guide: str = (
        "Film from the side at hip height, about 3 m away, with your whole body in frame. "
        "A second clip from the front lets the app check knee tracking."
    )

    def build_series(self, ctx: PoseContext, view: str) -> dict[str, Series]:
        knee_angle = ctx.angle("hip", "knee", "ankle")
        series = {
            "knee_angle": knee_angle,
            "hip_angle": ctx.angle("shoulder", "hip", "knee"),
            "torso_lean": ctx.tilt_from_vertical("shoulder", "hip"),
        }

        heel_y = ctx.point("heel")[:, 1]
        heel_lift = np.full_like(heel_y, np.nan)
        finite = knee_angle.values[np.isfinite(knee_angle.values)]
        if len(finite) > 1:
            # A heel rises relative to where it rested while standing tall.
            standing = knee_angle.values >= np.percentile(finite, 80)
            baseline = np.nanmedian(heel_y[standing])
            heel_lift = (baseline - heel_y) / ctx.shin_length()
        series["heel_lift"] = Series(heel_lift, ctx.confidence("heel", "ankle"), "shin lengths")

        knee_span = np.abs(ctx.point("knee", "left")[:, 0] - ctx.point("knee", "right")[:, 0])
        ankle_span = np.abs(ctx.point("ankle", "left")[:, 0] - ctx.point("ankle", "right")[:, 0])
        with np.errstate(invalid="ignore", divide="ignore"):
            series["knee_gap"] = Series(knee_span / ankle_span, ctx.both_confidence("knee", "ankle"), "ratio")
            shift = np.abs(ctx.midpoint("hip")[:, 0] - ctx.midpoint("ankle")[:, 0]) / ankle_span
        series["hip_shift"] = Series(shift, ctx.both_confidence("hip", "ankle"), "stance widths")
        series["hip_height"] = Series(-ctx.midpoint("hip")[:, 1] / ctx.leg_length(), ctx.both_confidence("hip"), "leg lengths")
        return series

    def rep_signal(self, ctx: PoseContext, series: dict[str, Series], view: str) -> RepSignal:
        if view == "side":
            return RepSignal(series["knee_angle"].values, 25.0, "knee_angle")
        return RepSignal(series["hip_height"].values, 0.10, None)

    def plausibility(self, ctx: PoseContext, series: dict[str, Series], reps: list[Rep], view: str) -> str | None:
        upright = np.nanpercentile(series["torso_lean"].values, 25)
        if upright > 55:
            return "The body stays bent over or horizontal, which does not match a squat."
        return None

    def photo_phase(self, ctx: PoseContext, series: dict[str, Series], view: str) -> str:
        # Side-on, the image angle is reliable. Otherwise use the coarser 3D estimate.
        angle = series["knee_angle"].values[0] if view == "side" else ctx.world_angle("hip", "knee", "ankle")[0]
        if angle <= 125:
            return "bottom"
        return "top" if angle >= 155 else "transition"
