"""Split a movement signal into repetitions.

Signal convention: high values mean the top of the movement (extended), low values the bottom.
Levels adapt to the clip's own range. Separate down and up levels stop small wobbles counting
as reps. A second, independent method (peak finding) cross-checks the count.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import find_peaks

_DOWN_LEVEL = 0.50
_UP_LEVEL = 0.25
_AT_TOP_LEVEL = 0.10
_MIN_REP_S = 0.5
_MAX_REP_S = 20.0
_MAX_SIGNAL_GAP_S = 0.5


@dataclass(frozen=True)
class Rep:
    start: int
    bottom: int
    end: int


@dataclass
class RepCount:
    reps: list[Rep] = field(default_factory=list)
    signal_range: float = 0.0
    peak_count: int = 0
    confidence: str = "none"  # "high", "medium", "low" or "none"


def _bridge_gaps(signal: np.ndarray, max_gap: int) -> np.ndarray:
    filled = signal.copy()
    missing = np.isnan(filled)
    if missing.all() or not missing.any():
        return filled
    indices = np.arange(len(filled))
    interpolated = np.interp(indices, indices[~missing], filled[~missing])
    run_ids = np.cumsum(~missing)
    for run in np.unique(run_ids[missing]):
        run_mask = missing & (run_ids == run)
        if run_mask.sum() <= max_gap and run_mask.nonzero()[0][0] > 0 and run_mask.nonzero()[0][-1] < len(filled) - 1:
            filled[run_mask] = interpolated[run_mask]
    return filled


def count_reps(signal: np.ndarray, fps: float, *, min_range: float) -> RepCount:
    """Count completed reps. A signal with too little movement returns no reps."""
    bridged = _bridge_gaps(signal, int(_MAX_SIGNAL_GAP_S * fps))
    valid = bridged[~np.isnan(bridged)]
    if len(valid) < fps:
        return RepCount()
    high, low = np.percentile(valid, [95, 5])
    span = float(high - low)
    if span < min_range:
        return RepCount(signal_range=span)

    down_level = high - _DOWN_LEVEL * span
    up_level = high - _UP_LEVEL * span
    at_top_level = high - _AT_TOP_LEVEL * span

    reps: list[Rep] = []
    descending = False
    bottom = 0
    descent_began = 0
    previous_end = 0
    for t, value in enumerate(bridged):
        if np.isnan(value):  # Lost the person: abandon any rep in progress.
            descending = False
            continue
        if not descending:
            if value < down_level:
                descending = True
                bottom = t
                descent_began = t
        else:
            if value < bridged[bottom]:
                bottom = t
            if value > up_level:
                descending = False
                start = _last_at_top(bridged, descent_began, previous_end, at_top_level)
                end = _first_at_top(bridged, t, at_top_level, down_level)
                duration = (end - start) / fps
                if _MIN_REP_S <= duration <= _MAX_REP_S:
                    reps.append(Rep(start, bottom, end))
                previous_end = end

    peaks, _ = find_peaks(-np.nan_to_num(bridged, nan=float(high)), prominence=0.4 * span, distance=max(1, int(_MIN_REP_S * fps)))
    difference = abs(len(peaks) - len(reps))
    confidence = "high" if difference == 0 else "medium" if difference == 1 else "low"
    return RepCount(reps=reps, signal_range=span, peak_count=len(peaks), confidence=confidence if reps else "none")


def _last_at_top(signal: np.ndarray, from_frame: int, floor: int, level: float) -> int:
    """Walk back from the descent to the last moment at the top of the movement."""
    for t in range(from_frame, floor - 1, -1):
        if not np.isnan(signal[t]) and signal[t] >= level:
            return t
    window = signal[floor:from_frame + 1]
    return floor + int(np.nanargmax(window))


def _first_at_top(signal: np.ndarray, from_frame: int, level: float, down_level: float) -> int:
    """Walk forward to the first moment back at the top, stopping if the next rep begins."""
    best = from_frame
    for t in range(from_frame, len(signal)):
        value = signal[t]
        if np.isnan(value) or value < down_level:
            return best
        if value >= level:
            return t
        if value > signal[best]:
            best = t
    return best
