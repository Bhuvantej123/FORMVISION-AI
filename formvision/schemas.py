"""The versioned analysis result: the contract between the engine and any interface."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

SCHEMA_VERSION = "1.0"

DISCLAIMER = (
    "General fitness and technique guidance only, not a substitute for a qualified trainer or "
    "medical professional. If you have a health condition, injury or concern, consult a doctor first. "
    "Minors should exercise under adult supervision."
)

NOT_MEASURABLE = (
    "Lower-back rounding",
    "Core bracing and muscle activation",
    "Shoulder-blade movement",
    "Weight distribution across the foot",
    "How much weight is being lifted",
)

CheckStatus = Literal["good", "borderline", "possible_issue", "could_not_assess"]
AnalysisStatus = Literal["ok", "could_not_assess", "unsupported_movement"]


class ViewInfo(BaseModel):
    kind: Literal["side", "front", "oblique", "unknown"]
    width_ratio: float | None = None
    supported: bool = False


class QualityInfo(BaseModel):
    tracked_share: float
    mean_visibility: float
    people_detected: int | None = None
    duration_s: float = 0.0
    fps: float = 0.0
    frame_count: int = 0
    width: int = 0
    height: int = 0


class RepInfo(BaseModel):
    index: int
    start_ms: int
    bottom_ms: int
    end_ms: int
    duration_s: float
    down_s: float
    up_s: float
    range_of_motion_deg: float | None = None  # None when the camera angle makes it unreliable
    metrics: dict[str, float | None] = {}


class HoldInfo(BaseModel):
    start_ms: int
    end_ms: int
    duration_s: float
    good_form_s: float | None = None


class ConsistencyInfo(BaseModel):
    reps_compared: int
    depth_spread: float | None = None  # Largest range between reps, in the signal's unit
    tempo_variation: float | None = None  # Standard deviation over the mean of rep durations
    depth_fade: float | None = None  # How much shallower the last reps were than the first


class CheckResult(BaseModel):
    id: str
    title: str
    status: CheckStatus
    value: float | None = None
    unit: str = ""
    reps_assessed: int = 0
    reps_flagged: int = 0
    message: str = ""
    cue: str = ""
    why: str = ""
    evidence_ms: int | None = None  # A moment in the video showing this finding


class SeriesData(BaseModel):
    timestamps_ms: list[int]
    series: dict[str, list[float | None]]
    units: dict[str, str]


class PoseTrack(BaseModel):
    """Everything a client needs to draw the skeleton over the standard video copy."""

    edges: list[tuple[int, int]]
    fps: float
    frames: list[list[float] | None]  # Flat [x, y, visibility] * 33, normalised to the frame


class AnalysisResult(BaseModel):
    schema_version: str = SCHEMA_VERSION
    exercise: str
    exercise_name: str
    media_type: Literal["video", "photo"]
    status: AnalysisStatus
    reasons: list[str] = []  # Why analysis could not run, or why parts of it could not
    guidance: list[str] = []  # What to do about it
    view: ViewInfo
    side: str | None = None
    quality: QualityInfo
    photo_phase: str | None = None
    rep_count: int | None = None
    rep_count_confidence: Literal["high", "medium", "low", "none"] | None = None
    reps: list[RepInfo] = []
    hold: HoldInfo | None = None
    consistency: ConsistencyInfo | None = None
    checks: list[CheckResult] = []
    top_feedback: list[str] = []  # Check ids, most important first
    series: SeriesData | None = None
    pose_track: PoseTrack | None = None
    pose_model: str = ""
    thresholds_status: Literal["provisional", "calibrated"] = "provisional"
    disclaimer: str = DISCLAIMER


class LiveCue(BaseModel):
    """A possible issue on a rep (or a hold) that just finished, said while the set goes on."""

    check_id: str
    title: str
    cue: str
    rep: int | None = None  # The rep it was seen on; None for a hold


class LiveUpdate(BaseModel):
    """What a live session sends back for one camera frame."""

    elapsed_s: float
    landmarks: list[float] | None = None  # Flat [x, y, visibility] * 33 for this frame, as in PoseTrack
    # The whole set so far, judged by the same pipeline as an upload. Refreshed about once a second,
    # otherwise None. Per-frame series and the pose track are left out to keep updates small.
    result: AnalysisResult | None = None
    cues: list[LiveCue] = []
    limit_reached: bool = False  # The session is at its maximum length and takes no more frames
