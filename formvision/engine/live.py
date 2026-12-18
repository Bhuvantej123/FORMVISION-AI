"""Analyse a set while it happens, from a live camera.

Frames arrive one at a time. Each one is turned into landmarks straight away, so the skeleton can be
drawn live. About once a second, everything so far is judged by the same pipeline that judges an
uploaded video (analyse_pose), so live and uploaded checks always agree. No video is kept: only
landmarks, which are discarded when the session ends.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..schemas import AnalysisResult, LiveCue, LiveUpdate
from .exercises import get_exercise
from .landmarks import LM, NUM_LANDMARKS
from .pipeline import MAX_DURATION_S, analyse_pose
from .pose import PoseBackend, PoseSequence
from .rules import load_rules

LIVE_FPS = 15.0  # Frames are resampled onto this even grid, which the pipeline assumes
SNAPSHOT_EVERY_MS = 1000
PEOPLE_EVERY_MS = 4000
_NEAREST_MS = 200  # A grid point with no camera frame this close counts as nobody detected
# Walking to and from the camera makes the body grow and shrink in the picture, which the pipeline
# rightly reads as a zoom. Live sessions always include that walk, so only the steady stretch is judged:
# frames where the body stays near its usual size. A jump or zoom inside that stretch is still refused.
_SCALE_TOLERANCE = 1.35
_BRIDGE_S = 0.5
_MIN_LEFT_OUT_S = 1.0


class LiveSessionClosed(Exception):
    pass


@dataclass
class LiveSession:
    exercise_id: str
    backend: PoseBackend
    max_duration_s: float = MAX_DURATION_S

    _image: list[np.ndarray] = field(default_factory=list)
    _world: list[np.ndarray] = field(default_factory=list)
    _visibility: list[np.ndarray] = field(default_factory=list)
    _timestamps: list[int] = field(default_factory=list)
    _size: tuple[int, int] = (0, 0)
    _people: list[int] = field(default_factory=list)
    _people_at: int | None = None
    _snapshot_at: int | None = None
    _flagged: dict[str, int] = field(default_factory=dict)
    _last_ok: AnalysisResult | None = None
    _last_ok_ms: int = 0
    closed: bool = False

    def __post_init__(self) -> None:
        self.spec = get_exercise(self.exercise_id)
        self._stream = self.backend.open_stream()
        self._rules = load_rules(self.spec.id)

    @property
    def elapsed_s(self) -> float:
        return (self._timestamps[-1] - self._timestamps[0]) / 1000.0 if self._timestamps else 0.0

    def add_frame(self, rgb: np.ndarray, timestamp_ms: int) -> LiveUpdate:
        if self.closed:
            raise LiveSessionClosed
        if self.elapsed_s >= self.max_duration_s:
            return LiveUpdate(elapsed_s=round(self.elapsed_s, 2), limit_reached=True)
        # The landmarker needs strictly increasing timestamps; a browser clock can repeat one.
        timestamp_ms = int(timestamp_ms)
        if self._timestamps and timestamp_ms <= self._timestamps[-1]:
            timestamp_ms = self._timestamps[-1] + 1

        image, world, visibility = self._stream.process(rgb, timestamp_ms)
        self._image.append(image)
        self._world.append(world)
        self._visibility.append(visibility)
        self._timestamps.append(timestamp_ms)
        self._size = (rgb.shape[1], rgb.shape[0])

        if self._people_at is None or timestamp_ms - self._people_at >= PEOPLE_EVERY_MS:
            self._people.append(self.backend.count_people(rgb))
            self._people_at = timestamp_ms

        update = LiveUpdate(elapsed_s=round(self.elapsed_s, 2), landmarks=_frame_row(image, visibility))
        if self._snapshot_at is None or timestamp_ms - self._snapshot_at >= SNAPSHOT_EVERY_MS:
            self._snapshot_at = timestamp_ms
            result = self._analyse()
            update.cues = self._new_cues(result)
            update.result = result.model_copy(update={"series": None, "pose_track": None})
        return update

    def finish(self) -> AnalysisResult:
        """Judge the whole set. If its end cannot be judged (often the walk back to stop the camera),
        fall back to the last moment it could, and say what was left out."""
        if self.closed:
            raise LiveSessionClosed
        try:
            result = self._analyse() if self._timestamps else None
        finally:
            self.close()
        if result is None:
            raise LiveSessionClosed
        if result.status != "ok" and self._last_ok is not None:
            left_out = (self._timestamps[-1] - self._last_ok_ms) / 1000.0
            fallback = self._last_ok.model_copy(deep=True)
            fallback.reasons.append(
                f"The last {left_out:.0f} seconds were left out, because they could not be assessed: {result.reasons[0] if result.reasons else 'unknown reason'}"
            )
            result = fallback
        result.reasons.append("Checked live from your camera. No video was recorded.")
        return result

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self._stream.close()

    # ------------------------------------------------------------ internals

    def _analyse(self) -> AnalysisResult:
        people = int(np.median(self._people)) if self._people else None
        sequence = self._sequence()
        span = _steady_span(sequence)
        trimmed = span is not None and (sequence.frame_count - (span[1] - span[0] + 1)) / LIVE_FPS >= _MIN_LEFT_OUT_S
        if trimmed:
            sequence = _slice(sequence, span)
        result = analyse_pose(self.spec, sequence, people=people, model=self.backend.name)
        if trimmed:
            start_s, end_s = span[0] / LIVE_FPS, span[1] / LIVE_FPS
            result.reasons.append(f"Judged from {start_s:.0f} s to {end_s:.0f} s of the session. Moving to and from the camera was left out.")
        if result.status == "ok":
            self._last_ok, self._last_ok_ms = result, self._timestamps[-1]
        return result

    def _sequence(self) -> PoseSequence:
        """Resample the uneven camera frames onto an even grid, nearest frame first."""
        times = np.asarray(self._timestamps, dtype=float)
        grid = np.arange(times[0], times[-1] + 1e-6, 1000.0 / LIVE_FPS)
        right = np.clip(np.searchsorted(times, grid), 0, len(times) - 1)
        left = np.clip(right - 1, 0, len(times) - 1)
        nearest = np.where(np.abs(times[left] - grid) <= np.abs(times[right] - grid), left, right)
        missing = np.abs(times[nearest] - grid) > _NEAREST_MS

        image = np.stack(self._image)[nearest]
        world = np.stack(self._world)[nearest]
        visibility = np.stack(self._visibility)[nearest]
        image[missing] = np.nan
        world[missing] = np.nan
        visibility[missing] = 0.0
        return PoseSequence(
            image=image, world=world, visibility=visibility,
            timestamps_ms=np.round(grid - grid[0]).astype(int), width=self._size[0], height=self._size[1],
        )

    def _new_cues(self, result: AnalysisResult) -> list[LiveCue]:
        """Possible issues on reps that finished since the last update, using each check's own cue."""
        if result.status != "ok":
            return []
        by_id = {check.id: check for check in result.checks}
        cues = []
        for rule in self._rules:
            check = by_id.get(rule.id)
            if check is None or check.status == "could_not_assess":
                continue
            if self.spec.mode == "hold":
                flagged = 1 if check.status == "possible_issue" else 0
            else:
                flagged = check.reps_flagged
            if flagged > self._flagged.get(rule.id, 0):
                cues.append(LiveCue(check_id=rule.id, title=rule.title, cue=rule.cue, rep=result.rep_count if self.spec.mode == "reps" else None))
            self._flagged[rule.id] = max(flagged, self._flagged.get(rule.id, 0))
        return cues


def _steady_span(sequence: PoseSequence) -> tuple[int, int] | None:
    """The longest stretch where the body stays near its usual size in the picture.

    Shin length barely changes with movement, so it measures distance from the camera, as the
    pipeline's own zoom check does. Brief dropouts are bridged so one noisy moment does not split it.
    """
    px = sequence.pixels()
    shins = np.stack([
        np.linalg.norm(px[:, LM.LEFT_KNEE] - px[:, LM.LEFT_ANKLE], axis=1),
        np.linalg.norm(px[:, LM.RIGHT_KNEE] - px[:, LM.RIGHT_ANKLE], axis=1),
    ])
    found = np.isfinite(shins).any(axis=0)
    if not found.any():
        return None
    shin = np.where(found, np.nanmax(np.where(np.isfinite(shins), shins, -np.inf), axis=0), np.nan)
    usual = float(np.nanmedian(shin))
    with np.errstate(invalid="ignore"):
        steady = found & (shin <= usual * _SCALE_TOLERANCE) & (shin >= usual / _SCALE_TOLERANCE)
    gap = int(round(_BRIDGE_S * LIVE_FPS))
    edges = np.flatnonzero(np.diff(np.concatenate(([1], steady.astype(int), [1]))))
    for start, stop in zip(edges[::2], edges[1::2]):
        if stop - start <= gap and start > 0 and stop < len(steady):
            steady[start:stop] = True
    edges = np.flatnonzero(np.diff(np.concatenate(([0], steady.astype(int), [0]))))
    if len(edges) == 0:
        return None
    starts, stops = edges[::2], edges[1::2]
    longest = int(np.argmax(stops - starts))
    return int(starts[longest]), int(stops[longest]) - 1


def _slice(sequence: PoseSequence, span: tuple[int, int]) -> PoseSequence:
    keep = slice(span[0], span[1] + 1)
    return PoseSequence(
        image=sequence.image[keep], world=sequence.world[keep], visibility=sequence.visibility[keep],
        timestamps_ms=sequence.timestamps_ms[keep] - sequence.timestamps_ms[span[0]], width=sequence.width, height=sequence.height,
    )


def _frame_row(image: np.ndarray, visibility: np.ndarray) -> list[float] | None:
    if np.isnan(image[0, 0]):
        return None
    row = np.column_stack((image[:NUM_LANDMARKS, :2], visibility[:NUM_LANDMARKS]))
    return [round(float(v), 4) for v in row.ravel()]
