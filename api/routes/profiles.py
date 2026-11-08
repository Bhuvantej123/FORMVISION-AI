"""Profiles and workout plans."""

from __future__ import annotations

from flask import Blueprint

from formvision.store.db import DuplicateProfile
from formvision.trainer.planner import generate_plan

from ..docs import route
from ..errors import ApiError
from ..schemas import PlanOut, ProfileCreate, ProfileOut, StrictProfile
from .deps import plan_or_404, profile_or_404, store

bp = Blueprint("profiles", __name__)


def _core_profile(body: StrictProfile):
    from formvision.trainer.models import Profile

    return Profile(**body.model_dump(exclude={"name"}))


@route(bp, "/profiles", summary="List profiles", tag="Profiles", response=list[ProfileOut])
def list_profiles() -> list[ProfileOut]:
    return [ProfileOut(id=pid, name=name, profile=store().get_profile(pid)) for pid, name in store().list_profiles()]


@route(bp, "/profiles", "POST", summary="Create a profile", tag="Profiles", response=ProfileOut, status=201, body=ProfileCreate, errors=(400, 409))
def create_profile(body: ProfileCreate) -> ProfileOut:
    profile = _core_profile(body)
    try:
        profile_id = store().create_profile(body.name, profile)
    except DuplicateProfile as error:
        raise ApiError(409, "duplicate_profile", str(error)) from error
    return ProfileOut(id=profile_id, name=body.name, profile=profile)


@route(bp, "/profiles/<int:profile_id>", summary="Get one profile", tag="Profiles", response=ProfileOut, errors=(404,))
def get_profile(profile_id: int) -> ProfileOut:
    profile = profile_or_404(profile_id)
    name = dict(store().list_profiles())[profile_id]
    return ProfileOut(id=profile_id, name=name, profile=profile)


@route(bp, "/profiles/<int:profile_id>", "PUT", summary="Update a profile. Generate a new plan afterward to apply the changes", tag="Profiles", response=ProfileOut, body=StrictProfile, errors=(400, 404))
def update_profile(profile_id: int, body: StrictProfile) -> ProfileOut:
    profile_or_404(profile_id)
    profile = _core_profile(body)
    store().update_profile(profile_id, profile)
    return ProfileOut(id=profile_id, name=dict(store().list_profiles())[profile_id], profile=profile)


@route(bp, "/profiles/<int:profile_id>", "DELETE", summary="Delete a person and everything stored about them", tag="Profiles", status=204, errors=(404,))
def delete_profile(profile_id: int) -> None:
    profile_or_404(profile_id)
    store().delete_profile(profile_id)


@route(bp, "/profiles/<int:profile_id>/plan", "POST", summary="Generate and save a new plan. Refused until the safety conditions are accepted", tag="Plans", response=PlanOut, status=201, errors=(403, 404))
def create_plan(profile_id: int) -> PlanOut:
    profile = profile_or_404(profile_id)
    plan = generate_plan(profile, store().overrides(profile_id))
    store().save_plan(profile_id, plan)
    return PlanOut(plan=plan, up_to_date=True)


@route(bp, "/profiles/<int:profile_id>/plan", summary="Get the current plan", tag="Plans", response=PlanOut, errors=(404,))
def get_plan(profile_id: int) -> PlanOut:
    profile = profile_or_404(profile_id)
    plan = plan_or_404(profile_id)
    return PlanOut(plan=plan, up_to_date=plan.profile == profile)
