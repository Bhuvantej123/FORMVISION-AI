"""Data shapes for the trainer. Shared with any interface through JSON."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

AgeGroup = Literal["teen", "young_adult", "adult", "senior"]
Level = Literal["beginner", "intermediate", "advanced", "veteran"]
Goal = Literal["general_fitness", "strength", "weight_management", "flexibility", "mobility"]
Equipment = Literal["none", "home", "gym"]
Limitation = Literal["knee", "lower_back", "shoulder", "wrist", "balance", "other"]
Category = Literal["strength", "cardio", "flexibility", "balance"]
Pattern = Literal["squat", "hinge", "push", "pull", "lunge", "core", "cardio", "balance", "mobility"]
Effort = Literal["easy", "ok", "hard"]

AGE_BANDS: dict[str, str] = {"teen": "13 to 17", "young_adult": "18 to 29", "adult": "30 to 59", "senior": "60 and over"}


class Profile(BaseModel):
    age_group: AgeGroup
    level: Level
    goal: Goal
    equipment: Equipment
    days_per_week: int = Field(ge=1, le=7)
    minutes_per_session: int = Field(ge=10, le=120)
    limitations: list[Limitation] = []
    acknowledged_disclaimer: bool = False
    adult_supervision_confirmed: bool = False  # Required for teens


class Exercise(BaseModel):
    id: str
    name: str
    category: Category
    pattern: Pattern
    difficulty: int = Field(ge=1, le=4)
    equipment: Equipment
    impact: Literal["low", "moderate", "high"]
    load: Literal["bodyweight", "external"]
    dose: Literal["reps", "hold", "time"]
    per_side: bool = False
    avoid_if: list[Limitation] = []
    not_for_ages: list[AgeGroup] = []
    target_muscles: list[str] = Field(min_length=1)
    starting_position: str = Field(min_length=1)
    steps: list[str] = Field(min_length=2)
    breathing: str = Field(min_length=1)
    common_mistakes: list[str] = Field(min_length=1)
    safety_tips: list[str] = Field(min_length=1)
    easier: str | None = None
    harder: str | None = None
    form_check: str | None = None  # Engine exercise id, when form analysis is available


class RoutineStep(BaseModel):
    name: str
    seconds: int
    how: str


class Routine(BaseModel):
    id: str
    name: str
    kind: Literal["warm_up", "cool_down"]
    gentle: bool = False
    steps: list[RoutineStep] = Field(min_length=1)

    @property
    def seconds(self) -> int:
        return sum(step.seconds for step in self.steps)


class PlanItem(BaseModel):
    exercise_id: str
    name: str
    pattern: Pattern
    sets: int
    low: int
    high: int
    unit: Literal["reps", "seconds"]
    per_side: bool = False
    rest_s: int
    effort: str = ""
    load_guidance: str | None = None
    reason: str
    form_check: str | None = None
    estimated_s: int


class Session(BaseModel):
    day: int  # 0 is Monday
    day_name: str
    kind: Literal["full_body", "upper", "lower", "movement"]
    warm_up: Routine
    items: list[PlanItem]
    cool_down: Routine
    estimated_minutes: float


class GuidelineCheck(BaseModel):
    """Compares this plan with WHO guidance, using only what the plan itself contains."""

    source: str
    guideline: str
    planned_aerobic_minutes: int
    target_aerobic_minutes: int
    planned_strength_days: int
    target_strength_days: int
    planned_balance_days: int
    target_balance_days: int | None = None
    notes: list[str] = []


class Plan(BaseModel):
    profile: Profile
    sessions: list[Session]
    notices: list[str]
    unfilled: list[str] = []  # Movement types with no suitable exercise, stated honestly
    guideline: GuidelineCheck


class WorkoutEntry(BaseModel):
    exercise_id: str
    unit: Literal["reps", "seconds"]
    # Reps or seconds actually done in each set
    amounts: list[Annotated[float, Field(ge=0, le=7200)]] = Field(min_length=1, max_length=20)
    target_sets: int = Field(ge=1, le=20)
    target_low: int = Field(ge=0)
    target_high: int = Field(ge=0)
    effort: Effort
    pain: bool = False


class WorkoutLog(BaseModel):
    performed_on: date
    entries: list[WorkoutEntry] = Field(min_length=1, max_length=50)
    notes: str = Field(default="", max_length=1000)


class StoredWorkout(WorkoutLog):
    id: int


class StoredAnalysis(BaseModel):
    id: int
    created_on: date
    exercise: str
    media_type: str
    status: str
    view: str
    rep_count: int | None = None
    hold_seconds: float | None = None
    good_form_seconds: float | None = None
    mean_rom_deg: float | None = None
    checks: dict[str, str] = {}  # Check id to status


class Recommendation(BaseModel):
    pattern: Pattern
    exercise_id: str
    exercise_name: str
    action: Literal["progress_variation", "increase_target", "hold", "step_back", "not_enough_data"]
    message: str
    next_exercise_id: str | None = None
    next_exercise_name: str | None = None
    sessions_used: int = 0
    consult_doctor: bool = False
