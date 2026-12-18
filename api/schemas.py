"""Request and response shapes that exist only at the HTTP layer. Core models are reused directly."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from formvision.schemas import AnalysisResult, AnalysisStatus
from formvision.trainer.models import Exercise, Plan, Profile, WorkoutLog


class ErrorItem(BaseModel):
    code: str
    message: str
    details: list[dict] = []


class ErrorEnvelope(BaseModel):
    error: ErrorItem


class PageMeta(BaseModel):
    total: int
    limit: int
    offset: int


class PageQuery(BaseModel):
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class StrictProfile(Profile):
    """Unknown fields are refused, so a misspelt limitation cannot silently do nothing."""

    model_config = ConfigDict(extra="forbid")


class ProfileCreate(StrictProfile):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class ProfileOut(BaseModel):
    id: int
    name: str
    profile: Profile


class PlanOut(BaseModel):
    plan: Plan
    up_to_date: bool  # False when the profile changed after this plan was generated


class WorkoutCreate(WorkoutLog):
    model_config = ConfigDict(extra="forbid")


class CreatedId(BaseModel):
    id: int


class ExerciseQuery(BaseModel):
    category: Literal["strength", "cardio", "flexibility", "balance"] | None = None
    pattern: Literal["squat", "hinge", "push", "pull", "lunge", "core", "cardio", "balance", "mobility"] | None = None
    form_check: bool | None = None
    profile_id: int | None = None


class ExerciseOut(Exercise):
    suitable: bool | None = None  # Only set when the request names a profile


class Option(BaseModel):
    value: str
    label: str


class ProfileOptions(BaseModel):
    """Everything a client needs to build the profile form, from the same source as validation."""

    age_groups: list[Option]
    levels: list[Option]
    goals: list[Option]
    equipment: list[Option]
    limitations: list[Option]
    days_per_week: tuple[int, int]
    minutes_per_session: tuple[int, int]
    disclaimer: str


class AnalysableExercise(BaseModel):
    id: str
    name: str
    mode: Literal["reps", "hold"]
    views: list[str]
    camera_guide: str


class AnalysisCatalog(BaseModel):
    exercises: list[AnalysableExercise]
    not_measurable: list[str]
    video_types: list[str]
    photo_types: list[str]
    max_upload_mb: int
    max_duration_s: float
    disclaimer: str


class JobError(BaseModel):
    code: str
    message: str


class JobOut(BaseModel):
    id: str
    status: Literal["queued", "running", "completed", "failed"]
    stage: str
    progress: float
    exercise: str
    media_type: Literal["video", "photo"]
    profile_id: int | None = None
    analysis_id: int | None = None  # Set when the result was saved to the person's history
    analysis_status: AnalysisStatus | None = None  # ok, could_not_assess or unsupported_movement
    error: JobError | None = None
    result_url: str | None = None
    media_url: str | None = None
    expires_at: datetime | None = None  # When the temporary media copy and full result are deleted


class AcceptProgression(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exercise_id: str
    next_exercise_id: str


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    pose_model_available: bool
    database_available: bool
    jobs_pending: int
    version: str


class LiveStart(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exercise: str
    profile_id: int | None = None  # When given, the finished set is saved to this person's history


class LiveSessionOut(BaseModel):
    id: str
    exercise: str
    exercise_name: str
    mode: Literal["reps", "hold"]
    camera_guide: str
    edges: list[tuple[int, int]]  # Skeleton bones, as in PoseTrack, for drawing live landmarks
    max_duration_s: float
    frame_rate: float  # The most frames a second worth sending
    max_frame_kb: int


class LiveResult(BaseModel):
    result: AnalysisResult
    analysis_id: int | None = None  # Set when the set was saved to the person's history
