"""Run analyses on one background worker, so requests never wait on video processing.

Uploaded files are temporary. The original is deleted as soon as analysis ends. A standard copy
stays only so the person can replay their result, and is deleted when the job expires, when the
client asks, or when the server stops or restarts. Only measurements reach the database.
"""

from __future__ import annotations

import logging
import shutil
import sqlite3
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image

from formvision.engine.media import MediaError, load_image
from formvision.engine.pipeline import analyse_photo, analyse_video
from formvision.engine.pose import PoseBackend
from formvision.schemas import AnalysisResult
from formvision.store import Store

logger = logging.getLogger(__name__)

_JANITOR_INTERVAL_S = 60.0


class QueueFull(Exception):
    pass


class JobStillRunning(Exception):
    pass


@dataclass
class Job:
    id: str
    exercise: str
    media_type: str
    profile_id: int | None
    directory: Path
    source: Path
    status: str = "queued"
    stage: str = "Waiting to start"
    progress: float = 0.0
    analysis_id: int | None = None
    result: AnalysisResult | None = None
    media_path: Path | None = None
    error_code: str | None = None
    error_message: str | None = None
    expires_at: datetime | None = None
    future: Future | None = field(default=None, repr=False)

    @property
    def finished(self) -> bool:
        return self.status in ("completed", "failed")


class JobManager:
    def __init__(self, work_root: Path, store: Store, backend_factory: Callable[[], PoseBackend], *, ttl_s: float = 3600.0, max_pending: int = 3) -> None:
        self._root = Path(work_root) / "jobs"
        self._store = store
        self._backend_factory = backend_factory
        self._backend: PoseBackend | None = None
        self._ttl = timedelta(seconds=ttl_s)
        self._max_pending = max_pending
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="analysis")
        self._stop = threading.Event()
        # Anything left over from an earlier run is someone's video, and is no longer needed.
        shutil.rmtree(self._root, ignore_errors=True)
        self._root.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._janitor, name="job-janitor", daemon=True).start()

    # ------------------------------------------------------------ public

    def new_upload_path(self, suffix: str) -> tuple[str, Path]:
        """Create a private folder for an upload. The client's filename is never used."""
        job_id = uuid.uuid4().hex
        directory = self._root / job_id
        directory.mkdir(parents=True)
        return job_id, directory / f"upload{suffix}"

    def discard_upload(self, job_id: str) -> None:
        shutil.rmtree(self._root / job_id, ignore_errors=True)

    def submit(self, job_id: str, source: Path, exercise: str, media_type: str, profile_id: int | None) -> Job:
        self.purge_expired()
        with self._lock:
            if self.pending_count_locked() >= self._max_pending:
                raise QueueFull
            job = Job(id=job_id, exercise=exercise, media_type=media_type, profile_id=profile_id, directory=source.parent, source=source)
            self._jobs[job_id] = job
            job.future = self._executor.submit(self._run, job)
        return job

    def get(self, job_id: str) -> Job | None:
        self.purge_expired()
        with self._lock:
            return self._jobs.get(job_id)

    def delete(self, job_id: str) -> bool:
        """Delete a job and its files now. A job that is already running cannot be interrupted."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            if job.status == "running":
                raise JobStillRunning
            if job.future is not None:
                job.future.cancel()
            del self._jobs[job_id]
        shutil.rmtree(job.directory, ignore_errors=True)
        return True

    def pending_count(self) -> int:
        with self._lock:
            return self.pending_count_locked()

    def pending_count_locked(self) -> int:
        return sum(not job.finished for job in self._jobs.values())

    def purge_expired(self, now: datetime | None = None) -> int:
        now = now or datetime.now(timezone.utc)
        with self._lock:
            expired = [job for job in self._jobs.values() if job.finished and job.expires_at is not None and job.expires_at <= now]
            for job in expired:
                del self._jobs[job.id]
        for job in expired:
            shutil.rmtree(job.directory, ignore_errors=True)
        return len(expired)

    def wait(self, job_id: str, timeout: float | None = None) -> None:
        """Block until a job ends. For scripts and tests. Web clients should poll instead."""
        job = self.get(job_id)
        if job is not None and job.future is not None:
            job.future.result(timeout=timeout)

    def shutdown(self) -> None:
        self._stop.set()
        self._executor.shutdown(wait=True, cancel_futures=True)
        shutil.rmtree(self._root, ignore_errors=True)

    # ------------------------------------------------------------ worker

    def _set_progress(self, job: Job, stage: str, fraction: float) -> None:
        with self._lock:
            job.stage, job.progress = stage, round(min(1.0, max(0.0, fraction)), 3)

    def _run(self, job: Job) -> None:
        with self._lock:
            job.status = "running"
        try:
            backend = self._get_backend()
            if job.media_type == "video":
                result, media = analyse_video(
                    job.source, job.exercise, work_dir=job.directory, backend=backend, include_track=True,
                    on_progress=lambda stage, fraction: self._set_progress(job, stage, fraction),
                )
            else:
                self._set_progress(job, "Checking your form", 0.3)
                media = self._standard_photo(job)
                result = analyse_photo(media, job.exercise, backend=backend, include_track=True)
            analysis_id = self._save(job, result)
            self._finish(job, "completed", result=result, media=media, analysis_id=analysis_id)
        except MediaError as error:
            self._finish(job, "failed", code="unreadable_media", message=str(error))
        except FileNotFoundError:
            logger.exception("Analysis could not start")
            self._finish(job, "failed", code="analysis_unavailable", message="Analysis is not available right now, because the pose model is missing on the server.")
        except Exception:
            logger.exception("Analysis failed for job %s", job.id)
            self._finish(job, "failed", code="analysis_failed", message="This file could not be analysed. Please try again with a different clip.")
        finally:
            job.source.unlink(missing_ok=True)
            shutil.rmtree(job.directory / "pose", ignore_errors=True)  # Derived from the video, so also temporary

    def _get_backend(self) -> PoseBackend:
        if self._backend is None:
            self._backend = self._backend_factory()
        return self._backend

    @staticmethod
    def _standard_photo(job: Job) -> Path:
        """An upright JPEG the browser can show, whatever was uploaded."""
        target = job.directory / "photo.jpg"
        Image.fromarray(load_image(job.source)).save(target, quality=90)
        return target

    def _save(self, job: Job, result: AnalysisResult) -> int | None:
        if job.profile_id is None:
            return None
        try:
            return self._store.save_analysis(job.profile_id, result)
        except sqlite3.IntegrityError:  # The profile was deleted during analysis, so respect that.
            logger.info("Profile %s was deleted while job %s ran", job.profile_id, job.id)
            return None

    def _finish(self, job: Job, status: str, *, result: AnalysisResult | None = None, media: Path | None = None, analysis_id: int | None = None, code: str | None = None, message: str | None = None) -> None:
        with self._lock:
            job.status, job.result, job.media_path, job.analysis_id = status, result, media, analysis_id
            job.error_code, job.error_message = code, message
            job.progress = 1.0 if status == "completed" else job.progress
            job.stage = "Done" if status == "completed" else "Failed"
            job.expires_at = datetime.now(timezone.utc) + self._ttl
        if status == "failed":
            for path in job.directory.glob("*"):
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    path.unlink(missing_ok=True)

    def _janitor(self) -> None:
        while not self._stop.wait(_JANITOR_INTERVAL_S):
            self.purge_expired()
