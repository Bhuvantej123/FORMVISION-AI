"""Evaluate form checks. Thresholds and wording live in content/rules, never in code."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel

from ..schemas import CheckResult

RULES_DIR = Path(__file__).resolve().parents[2] / "content" / "rules"
COMMON_FILE = "_common"


class CheckRule(BaseModel):
    id: str
    title: str
    metric: str
    views: list[str]
    better: Literal["lower", "higher"]
    good: float  # At or better than this is good
    flag: float  # At or worse than this is a possible issue. Between the two is borderline.
    unit: str = "°"
    min_confidence: float = 0.5
    min_share: float = 0.5  # Share of assessed reps that must show it before it is reported
    min_reps: int = 1
    photo: bool = True
    message_good: str
    message_issue: str  # May use {value}. The share of affected reps is appended automatically.
    why: str
    cue: str


@dataclass(frozen=True)
class Sample:
    """One measured value of a metric, from one rep or one hold."""

    value: float
    confidence: float
    evidence_ms: int | None = None


@lru_cache
def load_rules(exercise_id: str) -> tuple[CheckRule, ...]:
    with open(RULES_DIR / f"{exercise_id}.json", encoding="utf-8") as handle:
        return tuple(CheckRule(**rule) for rule in json.load(handle)["checks"])


@lru_cache
def load_common_rules() -> tuple[CheckRule, ...]:
    return load_rules(COMMON_FILE)


def _grade(value: float, rule: CheckRule) -> str:
    distance_good = value - rule.good if rule.better == "lower" else rule.good - value
    distance_flag = rule.flag - value if rule.better == "lower" else value - rule.flag
    if distance_good <= 0:
        return "good"
    return "possible_issue" if distance_flag <= 0 else "borderline"


def unassessable(rule: CheckRule, message: str) -> CheckResult:
    return CheckResult(id=rule.id, title=rule.title, status="could_not_assess", unit=rule.unit, message=message, why=rule.why)


def evaluate_rule(rule: CheckRule, samples: list[Sample], view: str, *, photo: bool = False) -> CheckResult:
    """Grade one check across all its samples, or say honestly why it could not be judged."""
    if view not in rule.views:
        wanted = " or ".join(rule.views)
        return unassessable(rule, f"This cannot be judged from this camera angle. It needs a {wanted} view.")
    if photo and not rule.photo:
        return unassessable(rule, "This needs a video, because a single moment cannot show it.")
    usable = [s for s in samples if np.isfinite(s.value) and s.confidence >= rule.min_confidence]
    if not samples or len(usable) < 0.5 * len(samples):
        return unassessable(rule, "The body parts this check depends on were not seen clearly enough.")

    grades = [_grade(s.value, rule) for s in usable]
    flagged = grades.count("possible_issue")
    weak = flagged + grades.count("borderline")
    value = float(np.median([s.value for s in usable]))

    if flagged / len(usable) >= rule.min_share:
        status, count = "possible_issue", flagged
    elif weak / len(usable) >= rule.min_share:
        status, count = "borderline", weak
    else:
        status, count = "good", 0

    worst = max(usable, key=lambda s: s.value if rule.better == "lower" else -s.value)
    text = rule.message_good if status == "good" else rule.message_issue
    message = text.format(value=value)
    if status != "good" and len(usable) > 1:
        message += f" Seen on {count} of {len(usable)} reps."
    return CheckResult(
        id=rule.id,
        title=rule.title,
        status=status,
        value=round(value, 2),
        unit=rule.unit,
        reps_assessed=len(usable),
        reps_flagged=flagged,
        message=message,
        cue="" if status == "good" else rule.cue,
        why=rule.why,
        evidence_ms=worst.evidence_ms,
    )


def severity(result: CheckResult, rule: CheckRule) -> float:
    """How far past the good level a finding is, in units of the good-to-flag band."""
    if result.value is None:
        return 0.0
    band = abs(rule.flag - rule.good) or 1.0
    return abs(result.value - rule.good) / band


def rank_feedback(results: list[CheckResult], rules: dict[str, CheckRule], limit: int = 3) -> list[str]:
    """Pick the few findings most worth acting on, so feedback does not overwhelm."""
    order = {"possible_issue": 0, "borderline": 1}
    candidates = [r for r in results if r.status in order]
    candidates.sort(key=lambda r: (order[r.status], -severity(r, rules[r.id])))
    return [r.id for r in candidates[:limit]]
