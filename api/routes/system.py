"""Health, form options and API documentation."""

from __future__ import annotations

from typing import Literal, get_args

from flask import Blueprint, jsonify

from formvision import __version__
from formvision.engine.pose import DEFAULT_MODEL, MODEL_DIR
from formvision.schemas import DISCLAIMER
from formvision.trainer.models import AGE_BANDS, Equipment, Goal, Level, Limitation, Profile

from ..docs import openapi_document, route
from ..schemas import Health, Option, ProfileOptions
from .deps import jobs, store

bp = Blueprint("system", __name__)


def _options(kind: type[Literal], labels: dict[str, str] | None = None) -> list[Option]:  # type: ignore[valid-type]
    return [Option(value=value, label=(labels or {}).get(value) or value.replace("_", " ").capitalize()) for value in get_args(kind)]


@route(bp, "/health", summary="Check that the service, pose model and database are working", tag="System", response=Health)
def health() -> Health:
    model_ok = (MODEL_DIR / f"pose_landmarker_{DEFAULT_MODEL}.task").exists()
    try:
        store().list_profiles()
        database_ok = True
    except Exception:
        database_ok = False
    return Health(
        status="ok" if model_ok and database_ok else "degraded", pose_model_available=model_ok,
        database_available=database_ok, jobs_pending=jobs().pending_count(), version=__version__,
    )


@route(bp, "/options", summary="Choices for the profile form, and the safety notice", tag="System", response=ProfileOptions)
def options() -> ProfileOptions:
    age_labels = {key: f"{key.replace('_', ' ').capitalize()} ({band})" for key, band in AGE_BANDS.items()}
    fields = Profile.model_fields
    days = fields["days_per_week"].metadata
    minutes = fields["minutes_per_session"].metadata
    return ProfileOptions(
        age_groups=[Option(value=k, label=v) for k, v in age_labels.items()],
        levels=_options(Level),
        goals=_options(Goal),
        equipment=_options(Equipment, {"none": "No equipment", "home": "Home equipment", "gym": "Gym"}),
        limitations=_options(Limitation, {"lower_back": "Lower back"}),
        days_per_week=(days[0].ge, days[1].le),
        minutes_per_session=(minutes[0].ge, minutes[1].le),
        disclaimer=DISCLAIMER,
    )


@bp.get("/openapi.json")
def openapi():
    return jsonify(openapi_document())
