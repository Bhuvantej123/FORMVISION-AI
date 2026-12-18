"""Live form checks from a camera: start a session, send frames, finish. No video is stored."""

from __future__ import annotations

from flask import Blueprint, current_app, request

from formvision.engine.exercises import get_exercise
from formvision.engine.landmarks import SKELETON_EDGES
from formvision.engine.live import LIVE_FPS
from formvision.schemas import LiveUpdate
from formvision.trainer.planner import require_safety_acceptance

from ..docs import route
from ..errors import ApiError, not_found
from ..live import FrameUnreadable, LiveManager, LiveSessionClosed, LiveSessionMissing
from ..schemas import LiveResult, LiveSessionOut, LiveStart
from .deps import profile_or_404

bp = Blueprint("live", __name__)

MAX_FRAME_KB = 1024


def live() -> LiveManager:
    return current_app.extensions["live"]


@route(bp, "/live/sessions", "POST", summary="Start a live form check from a camera. Starting one ends any other", tag="Live", body=LiveStart, response=LiveSessionOut, status=201, errors=(403, 404, 503))
def start_session(body: LiveStart) -> LiveSessionOut:
    try:
        spec = get_exercise(body.exercise)
    except ValueError as error:
        raise ApiError(422, "unsupported_exercise", str(error)) from error
    if body.profile_id is not None:
        # The finished set goes into this person's history, so the same safety conditions as plans apply.
        require_safety_acceptance(profile_or_404(body.profile_id))
    try:
        session_id, session = live().start(spec.id, body.profile_id)
    except FileNotFoundError as error:
        raise ApiError(503, "analysis_unavailable", "Live checks are not available right now, because the pose model is missing on the server.") from error
    return LiveSessionOut(
        id=session_id, exercise=spec.id, exercise_name=spec.name, mode=spec.mode, camera_guide=spec.camera_guide,
        edges=list(SKELETON_EDGES), max_duration_s=session.max_duration_s, frame_rate=LIVE_FPS, max_frame_kb=MAX_FRAME_KB,
    )


@route(
    bp, "/live/sessions/<session_id>/frames", "POST", summary="Send one camera frame (JPEG or PNG). Returns its skeleton, and about once a second the set judged so far",
    tag="Live", response=LiveUpdate, errors=(404, 409, 413, 415), multipart={"file": "file", "timestamp_ms": "integer"}, multipart_required=("file", "timestamp_ms"),
)
def send_frame(session_id: str) -> LiveUpdate:
    upload = request.files.get("file")
    if upload is None:
        raise ApiError(422, "file_required", "Please attach the camera frame as 'file'.")
    data = upload.read(MAX_FRAME_KB * 1024 + 1)
    if len(data) > MAX_FRAME_KB * 1024:
        raise ApiError(413, "frame_too_large", f"Each camera frame must be under {MAX_FRAME_KB} KB.")
    try:
        timestamp_ms = int(request.form.get("timestamp_ms", ""))
    except ValueError as error:
        raise ApiError(422, "validation_error", "Some of the information sent is not valid.", [{"field": "timestamp_ms", "message": "Must be a whole number of milliseconds."}]) from error
    try:
        return live().frame(session_id, data, timestamp_ms)
    except LiveSessionMissing as error:
        raise not_found("live_session") from error
    except LiveSessionClosed as error:
        raise ApiError(409, "session_finished", "This live check has already finished.") from error
    except FrameUnreadable as error:
        raise ApiError(415, "unreadable_frame", "This camera frame could not be read as an image.") from error


@route(bp, "/live/sessions/<session_id>/finish", "POST", summary="Finish the set and judge it as a whole. Saved to history when the session has a profile", tag="Live", response=LiveResult, errors=(404, 409))
def finish_session(session_id: str) -> LiveResult:
    try:
        result, analysis_id = live().finish(session_id)
    except LiveSessionMissing as error:
        raise not_found("live_session") from error
    except LiveSessionClosed as error:
        raise ApiError(409, "nothing_recorded", "No camera frames reached the server, so there is nothing to check.") from error
    return LiveResult(result=result, analysis_id=analysis_id)


@route(bp, "/live/sessions/<session_id>", "DELETE", summary="Stop a live check without judging or saving it", tag="Live", status=204, errors=(404,))
def discard_session(session_id: str) -> None:
    if not live().discard(session_id):
        raise not_found("live_session")
