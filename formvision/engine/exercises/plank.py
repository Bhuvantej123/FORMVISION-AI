"""Plank: a timed hold, judged from the side."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..reps import Rep
from .base import ExerciseSpec, Metric, PoseContext, Requirement, Series

MAX_BODY_INCLINE = 35.0
_STRAIGHT_ARM_ABOVE = 130.0

_METRICS = (
    Metric("hip_sag_hold", "hip_sag", "hold", "p90"),
    Metric("hip_pike_hold", "hip_pike", "hold", "p90"),
    Metric("shoulder_stack_hold", "shoulder_stack", "hold", "median"),
)


@dataclass
class PlankSpec(ExerciseSpec):
    id: str = "plank"
    name: str = "Plank"
    mode: str = "hold"
    views: tuple[str, ...] = ("side",)
    requirements: tuple[Requirement, ...] = (
        Requirement(("shoulder", "hip", "ankle"), "shoulders, hips and ankles"),
    )
    metrics: tuple[Metric, ...] = _METRICS
    camera_guide: str = "Place the camera on the floor at your side, about 2 to 3 m away, with your whole body in frame."

    def build_series(self, ctx: PoseContext, view: str) -> dict[str, Series]:
        bend = ctx.bend("shoulder", "hip", "ankle")
        elbow = ctx.angle("shoulder", "elbow", "wrist")
        # Supported on the forearm, the elbow should sit under the shoulder. On straight arms, the wrist.
        support = np.where((elbow.values >= _STRAIGHT_ARM_ABOVE)[:, None], ctx.point("wrist"), ctx.point("elbow"))
        upper_arm = np.nanmedian(np.linalg.norm(ctx.point("shoulder") - ctx.point("elbow"), axis=1))
        return {
            "hip_sag": bend,
            "hip_pike": Series(-bend.values, bend.confidence),
            "body_incline": ctx.incline("shoulder", "ankle"),
            "elbow_angle": elbow,
            "shoulder_stack": Series(
                np.abs(ctx.point("shoulder")[:, 0] - support[:, 0]) / upper_arm,
                ctx.confidence("shoulder", "elbow", "wrist"),
                "upper-arm lengths",
            ),
        }

    def active_mask(self, ctx: PoseContext, series: dict[str, Series]) -> np.ndarray:
        return series["body_incline"].values <= MAX_BODY_INCLINE

    def plausibility(self, ctx: PoseContext, series: dict[str, Series], reps: list[Rep], view: str) -> str | None:
        elbow = series["elbow_angle"].values
        mask = self.active_mask(ctx, series)
        if mask.sum() < 2:
            return None  # The pipeline reports that no hold was found.
        if np.nanpercentile(elbow[mask], 95) - np.nanpercentile(elbow[mask], 5) > 45:
            return "The arms keep bending and straightening, which looks like push-ups rather than a plank."
        return None

    def photo_phase(self, ctx: PoseContext, series: dict[str, Series], view: str) -> str:
        return "hold" if series["body_incline"].values[0] <= MAX_BODY_INCLINE else "transition"
