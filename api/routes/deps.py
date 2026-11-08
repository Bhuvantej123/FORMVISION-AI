"""Small helpers shared by the route modules."""

from __future__ import annotations

from flask import current_app

from formvision.store import Store
from formvision.trainer.models import Plan, Profile

from ..errors import ApiError, not_found
from ..jobs import JobManager


def store() -> Store:
    return current_app.extensions["store"]


def jobs() -> JobManager:
    return current_app.extensions["jobs"]


def profile_or_404(profile_id: int) -> Profile:
    profile = store().get_profile(profile_id)
    if profile is None:
        raise not_found("profile")
    return profile


def plan_or_404(profile_id: int) -> Plan:
    plan = store().latest_plan(profile_id)
    if plan is None:
        raise ApiError(404, "plan_not_found", "This profile has no plan yet. Generate one first.")
    return plan
