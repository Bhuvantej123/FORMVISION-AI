"""The contract every exercise implements. A new exercise is one module plus one rules file."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..geometry import angle_from_horizontal, angle_from_vertical, joint_angle, segment_length, signed_line_deviation
from ..landmarks import LM
from ..reps import Rep
from ..signals import CleanPose


@dataclass
class Series:
    """A per-frame measurement and how much the landmarks behind it can be trusted."""

    values: np.ndarray
    confidence: np.ndarray
    unit: str = "deg"


@dataclass(frozen=True)
class Metric:
    """One number per rep (or hold), taken from a series over a phase of the movement."""

    id: str
    series: str
    phase: str  # "bottom", "top", "rep" or "hold"
    agg: str  # "min", "max", "median" or "p90"
    photo: bool = True  # False when a single frame cannot give this value


@dataclass(frozen=True)
class RepSignal:
    values: np.ndarray
    min_range: float  # Smallest movement that counts as real repetition, in the signal's unit
    rom_series: str | None  # Joint-angle series for range of motion, if this view allows it


class PoseContext:
    """Named access to landmarks, measured on the side of the body nearest the camera."""

    def __init__(self, pose: CleanPose) -> None:
        self.pose = pose
        self.side = self._nearer_side()

    def _nearer_side(self) -> str:
        names = ("SHOULDER", "ELBOW", "HIP", "KNEE", "ANKLE")
        left = [LM[f"LEFT_{n}"] for n in names]
        right = [LM[f"RIGHT_{n}"] for n in names]
        if not self.pose.detected.any():
            return "left"
        visibility = self.pose.visibility[self.pose.detected]
        return "left" if visibility[:, left].mean() >= visibility[:, right].mean() else "right"

    def _index(self, name: str, side: str | None) -> int:
        return LM[f"{(side or self.side).upper()}_{name.upper()}"]

    def point(self, name: str, side: str | None = None) -> np.ndarray:
        return self.pose.xy[:, self._index(name, side)]

    def confidence(self, *names: str, side: str | None = None) -> np.ndarray:
        return self.pose.visibility[:, [self._index(n, side) for n in names]].min(axis=1)

    def both_confidence(self, *names: str) -> np.ndarray:
        return np.minimum(self.confidence(*names, side="left"), self.confidence(*names, side="right"))

    def midpoint(self, name: str) -> np.ndarray:
        return (self.point(name, "left") + self.point(name, "right")) / 2

    def angle(self, a: str, b: str, c: str, side: str | None = None) -> Series:
        values = joint_angle(self.point(a, side), self.point(b, side), self.point(c, side))
        return Series(values, self.confidence(a, b, c, side=side))

    def tilt_from_vertical(self, top: str, bottom: str, side: str | None = None) -> Series:
        values = angle_from_vertical(self.point(top, side), self.point(bottom, side))
        return Series(values, self.confidence(top, bottom, side=side))

    def incline(self, a: str, b: str, side: str | None = None) -> Series:
        values = angle_from_horizontal(self.point(a, side), self.point(b, side))
        return Series(values, self.confidence(a, b, side=side))

    def bend(self, a: str, mid: str, c: str, side: str | None = None) -> Series:
        values = signed_line_deviation(self.point(a, side), self.point(mid, side), self.point(c, side))
        return Series(values, self.confidence(a, mid, c, side=side))

    def leg_length(self) -> float:
        """Typical hip-to-ankle length along the limb in pixels, stable across knee bend."""
        thigh = segment_length(self.point("hip"), self.point("knee"))
        shin = segment_length(self.point("knee"), self.point("ankle"))
        return _robust_length(thigh + shin)

    def shin_length(self) -> float:
        return _robust_length(segment_length(self.point("knee"), self.point("ankle")))

    def world_angle(self, a: str, b: str, c: str, side: str | None = None) -> np.ndarray:
        """3D angle from world landmarks. Noisier in depth: use only for coarse decisions."""
        world = self.pose.world
        pa, pb, pc = (world[:, self._index(n, side)] for n in (a, b, c))
        ba, bc = pa - pb, pc - pb
        with np.errstate(invalid="ignore", divide="ignore"):
            cosine = (ba * bc).sum(axis=-1) / (np.linalg.norm(ba, axis=-1) * np.linalg.norm(bc, axis=-1))
        return np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))


def _robust_length(lengths: np.ndarray) -> float:
    finite = lengths[np.isfinite(lengths)]
    return float(np.percentile(finite, 75)) if len(finite) else float("nan")


@dataclass(frozen=True)
class Requirement:
    """Body parts that must be seen, and how to explain it when they are not."""

    landmarks: tuple[str, ...]
    label: str


@dataclass
class ExerciseSpec:
    """Base class. Subclasses describe one exercise and hold no pipeline logic."""

    id: str = ""
    name: str = ""
    mode: str = "reps"  # "reps" or "hold"
    views: tuple[str, ...] = ("side",)
    requirements: tuple[Requirement, ...] = ()
    metrics: tuple[Metric, ...] = ()
    camera_guide: str = ""
    extra_series_units: dict[str, str] = field(default_factory=dict)

    def build_series(self, ctx: PoseContext, view: str) -> dict[str, Series]:
        raise NotImplementedError

    def rep_signal(self, ctx: PoseContext, series: dict[str, Series], view: str) -> RepSignal:
        raise NotImplementedError

    def active_mask(self, ctx: PoseContext, series: dict[str, Series]) -> np.ndarray | None:
        """Frames where the person is in position. None means every frame."""
        return None

    def plausibility(self, ctx: PoseContext, series: dict[str, Series], reps: list[Rep], view: str) -> str | None:
        """Return why this does not look like the selected exercise, or None if it does."""
        return None

    def photo_phase(self, ctx: PoseContext, series: dict[str, Series], view: str) -> str:
        """Which phase a single frame shows: "bottom", "top" or "transition"."""
        return "transition"
