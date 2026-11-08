"""Upload media, follow the background job, and fetch results and the temporary replay copy."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, current_app, request, send_file

from formvision.engine.exercises import get_exercise, supported_exercises
from formvision.engine.pipeline import MAX_DURATION_S
from formvision.schemas import DISCLAIMER, NOT_MEASURABLE, AnalysisResult
from formvision.trainer.planner import require_safety_acceptance

from ..docs import API_PREFIX, route
from ..errors import ApiError, not_found
from ..jobs import Job, JobStillRunning, QueueFull
from ..schemas import AnalysableExercise, AnalysisCatalog, JobError, JobOut
from .deps import jobs, profile_or_404, store

bp = Blueprint("analysis", __name__)

VIDEO_SUFFIXES = {".mp4", ".mov", ".webm", ".avi", ".mkv", ".m4v"}
PHOTO_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def _job_out(job: Job) -> JobOut:
    done = job.status == "completed"
    return JobOut(
        id=job.id, status=job.status, stage=job.stage, progress=job.progress, exercise=job.exercise,
        media_type=job.media_type, profile_id=job.profile_id, analysis_id=job.analysis_id,
        analysis_status=job.result.status if job.result else None,
        error=JobError(code=job.error_code, message=job.error_message) if job.error_code else None,
        result_url=f"{API_PREFIX}/analysis/jobs/{job.id}/result" if done else None,
        media_url=f"{API_PREFIX}/analysis/jobs/{job.id}/media" if done else None,
        expires_at=job.expires_at,
    )


def _job_or_404(job_id: str) -> Job:
    job = jobs().get(job_id)
    if job is None:
        raise not_found("job")
    return job


@route(bp, "/analysis/catalog", summary="Which exercises can be analysed, file limits, and what a camera cannot judge", tag="Analysis", response=AnalysisCatalog)
def catalog() -> AnalysisCatalog:
    return AnalysisCatalog(
        exercises=[AnalysableExercise(id=s.id, name=s.name, mode=s.mode, views=list(s.views), camera_guide=s.camera_guide) for s in supported_exercises()],
        not_measurable=list(NOT_MEASURABLE),
        video_types=sorted(s.lstrip(".") for s in VIDEO_SUFFIXES),
        photo_types=sorted(s.lstrip(".") for s in PHOTO_SUFFIXES),
        max_upload_mb=current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024),
        max_duration_s=MAX_DURATION_S,
        disclaimer=DISCLAIMER,
    )


@route(
    bp, "/analysis/jobs", "POST", summary="Upload a video or photo and start analysing it in the background. Poll the returned job for progress",
    tag="Analysis", response=JobOut, status=202, errors=(400, 403, 404, 413, 415, 422, 429),
    multipart={"file": "file", "exercise": "string", "profile_id": "integer"},
)
def create_job() -> JobOut:
    exercise = request.form.get("exercise", "")
    try:
        get_exercise(exercise)
    except ValueError as error:
        raise ApiError(422, "unsupported_exercise", str(error)) from error

    profile_id = _optional_profile_id()
    if profile_id is not None:
        # Results go into this person's history, so the same safety conditions as plans apply.
        require_safety_acceptance(profile_or_404(profile_id))

    upload = request.files.get("file")
    if upload is None or not upload.filename:
        raise ApiError(422, "file_required", "Please attach a video or photo as 'file'.")
    suffix = Path(upload.filename).suffix.lower()
    if suffix not in VIDEO_SUFFIXES | PHOTO_SUFFIXES:
        allowed = ", ".join(sorted(s.lstrip(".") for s in VIDEO_SUFFIXES | PHOTO_SUFFIXES))
        raise ApiError(415, "unsupported_file_type", f"This file type is not supported. Please use one of: {allowed}.")

    job_id, path = jobs().new_upload_path(suffix)
    try:
        upload.save(path)
        if path.stat().st_size == 0:
            raise ApiError(422, "empty_file", "This file is empty.")
        job = jobs().submit(job_id, path, exercise, "video" if suffix in VIDEO_SUFFIXES else "photo", profile_id)
    except QueueFull as error:
        jobs().discard_upload(job_id)
        raise ApiError(429, "queue_full", "Several analyses are already waiting. Please try again in a moment.") from error
    except ApiError:
        jobs().discard_upload(job_id)
        raise
    return _job_out(job)


def _optional_profile_id() -> int | None:
    raw = request.form.get("profile_id", "")
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError as error:
        raise ApiError(422, "validation_error", "Some of the information sent is not valid.", [{"field": "profile_id", "message": "Must be a whole number."}]) from error


@route(bp, "/analysis/jobs/<job_id>", summary="Status and progress of a job. A clip the app cannot judge is still a completed job, with analysis_status saying so", tag="Analysis", response=JobOut, errors=(404,))
def get_job(job_id: str) -> JobOut:
    return _job_out(_job_or_404(job_id))


@route(bp, "/analysis/jobs/<job_id>/result", summary="The full result, including the skeleton track and measurements over time", tag="Analysis", response=AnalysisResult, errors=(404, 409))
def get_result(job_id: str) -> AnalysisResult:
    job = _job_or_404(job_id)
    if job.status == "failed":
        raise ApiError(409, "job_failed", job.error_message or "This job failed.")
    if job.result is None:
        raise ApiError(409, "job_not_finished", "This analysis has not finished yet.")
    return job.result


@route(bp, "/analysis/jobs/<job_id>/media", summary="The temporary browser-playable copy that the skeleton track matches. Deleted when the job expires", tag="Analysis", binary=True, errors=(404, 409))
def get_media(job_id: str):
    job = _job_or_404(job_id)
    if job.media_path is None or not job.media_path.exists():
        raise ApiError(409, "media_not_available", "No media is available for this job.")
    mimetype = "video/mp4" if job.media_type == "video" else "image/jpeg"
    response = send_file(job.media_path.resolve(), mimetype=mimetype, conditional=True, max_age=0)
    response.headers["Cache-Control"] = "no-store"
    return response


@route(bp, "/analysis/jobs/<job_id>", "DELETE", summary="Delete a job and its temporary files now. Saved history is not affected", tag="Analysis", status=204, errors=(404, 409))
def delete_job(job_id: str) -> None:
    try:
        if not jobs().delete(job_id):
            raise not_found("job")
    except JobStillRunning as error:
        raise ApiError(409, "job_running", "This analysis is running and cannot be deleted until it finishes.") from error


@route(bp, "/profiles/<int:profile_id>/analyses/<int:analysis_id>", summary="One saved result. Per-frame data is not kept", tag="History", response=AnalysisResult, errors=(404,))
def get_saved_analysis(profile_id: int, analysis_id: int) -> AnalysisResult:
    profile_or_404(profile_id)
    result = store().get_analysis_result(profile_id, analysis_id)
    if result is None:
        raise not_found("analysis")
    return result
