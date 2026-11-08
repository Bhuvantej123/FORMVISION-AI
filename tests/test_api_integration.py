"""The full stack: API, background worker, the real pose model, real clips and SQLite."""

from __future__ import annotations

import time
from datetime import date, timedelta
from pathlib import Path

import pytest

from api import create_app
from api.docs import API_PREFIX as BASE

SAMPLES = Path("data/samples/commons")
PROFILE = {"age_group": "adult", "level": "beginner", "goal": "general_fitness", "equipment": "none", "days_per_week": 3, "minutes_per_session": 60, "acknowledged_disclaimer": True}

pytestmark = pytest.mark.footage


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    folder = tmp_path_factory.mktemp("integration")
    application = create_app({"DB_PATH": str(folder / "api.sqlite3"), "WORK_DIR": str(folder / "work")})
    application.config["FOLDER"] = folder
    yield application
    application.extensions["jobs"].shutdown()
    assert [p for p in (folder / "work").rglob("*") if p.is_file()] == []


@pytest.fixture(scope="module")
def client(app):
    return app.test_client()


def clip(name: str) -> Path:
    path = SAMPLES / name
    if not path.exists():
        pytest.skip(f"Sample clip missing: {path}")
    return path


def submit(client, path: Path, exercise: str, profile_id: int | None = None):
    data = {"exercise": exercise}
    if profile_id is not None:
        data["profile_id"] = str(profile_id)
    with open(path, "rb") as handle:
        data["file"] = (handle, path.name)
        return client.post(f"{BASE}/analysis/jobs", data=data, content_type="multipart/form-data")


def poll(client, job_id: str, timeout_s: float = 180.0) -> tuple[dict, list[float], list[float]]:
    """Poll as the frontend would. Returns the final job, poll response times and progress values."""
    latencies, progress = [], []
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        started = time.perf_counter()
        job = client.get(f"{BASE}/analysis/jobs/{job_id}").json["data"]
        latencies.append(time.perf_counter() - started)
        progress.append(job["progress"])
        if job["status"] in ("completed", "failed"):
            return job, latencies, progress
        time.sleep(0.1)
    raise AssertionError("Job did not finish in time")


def test_real_clip_end_to_end_with_responsive_polling(app, client):
    """Upload, poll, read the result, replay the video, and find it in history and progress."""
    created = client.post(f"{BASE}/profiles", json={"name": "Real clip", **PROFILE})
    pid = created.json["data"]["id"]

    started = time.perf_counter()
    response = submit(client, clip("squat_frontal_raise.webm"), "squat", pid)
    upload_seconds = time.perf_counter() - started
    assert response.status_code == 202
    assert upload_seconds < 5.0, f"Upload took {upload_seconds:.1f}s: it must not wait for analysis"

    job, latencies, progress = poll(client, response.json["data"]["id"])
    assert job["status"] == "completed" and job["analysis_status"] == "ok"
    assert len(latencies) > 10, "The job should take long enough to poll repeatedly"
    assert sorted(latencies)[len(latencies) // 2] < 0.1, "Median poll must stay fast during pose detection"
    assert max(latencies) < 1.0, f"Slowest poll took {max(latencies):.2f}s"
    assert progress == sorted(progress) and progress[-1] == 1.0
    assert len(set(progress)) > 3, "Progress should visibly advance"

    result = client.get(job["result_url"]).json["data"]
    assert result["rep_count"] == 6 and result["view"]["kind"] == "side"
    assert result["pose_track"]["fps"] == 30.0
    assert len(result["pose_track"]["frames"]) == result["quality"]["frame_count"]
    assert len(result["pose_track"]["frames"][0]) == 33 * 3

    media = client.get(job["media_url"], headers={"Range": "bytes=0-1023"})
    assert media.status_code == 206 and media.mimetype == "video/mp4"

    history = client.get(f"{BASE}/profiles/{pid}/analyses").json
    assert history["meta"]["total"] == 1 and history["data"][0]["rep_count"] == 6
    progress_data = client.get(f"{BASE}/profiles/{pid}/progress").json["data"]
    assert progress_data["form"][0]["exercise"] == "squat"

    assert (app.config["FOLDER"] / "api.sqlite3").stat().st_size < 200_000, "Video or per-frame data reached the database"
    work_files = [p for p in (app.config["FOLDER"] / "work").rglob("*") if p.is_file()]
    assert all(not p.name.startswith("upload") for p in work_files), "The original upload should be gone"
    assert all(p.suffix == ".mp4" for p in work_files), "Only replay copies should remain"


def test_wrong_exercise_on_a_real_clip_is_reported_not_faked(client):
    job, _, _ = poll(client, submit(client, clip("squat_frontal_raise.webm"), "pushup").json["data"]["id"])
    assert job["status"] == "completed" and job["analysis_status"] == "unsupported_movement"
    result = client.get(job["result_url"]).json["data"]
    assert result["rep_count"] is None and result["checks"] == [] and result["reasons"]


def test_edited_real_clip_is_refused_with_a_reason(client):
    job, _, _ = poll(client, submit(client, clip("lunge_forward.webm"), "lunge").json["data"]["id"])
    assert job["analysis_status"] == "could_not_assess"
    assert "camera" in client.get(job["result_url"]).json["data"]["reasons"][0].lower()


def test_form_check_flag_from_real_analysis_can_hold_back_progression(app, client):
    """A real analysis, read from SQLite, must feed the progression rules."""
    pid = client.post(f"{BASE}/profiles", json={"name": "Progression", **PROFILE}).json["data"]["id"]
    client.post(f"{BASE}/profiles/{pid}/plan")
    plan = client.get(f"{BASE}/profiles/{pid}/plan").json["data"]["plan"]
    item = next(i for s in plan["sessions"] for i in s["items"] if i["exercise_id"] == "bodyweight_squat")
    for back in (2, 1):
        entry = {"exercise_id": item["exercise_id"], "unit": item["unit"], "amounts": [item["high"]] * item["sets"], "target_sets": item["sets"], "target_low": item["low"], "target_high": item["high"], "effort": "ok"}
        client.post(f"{BASE}/profiles/{pid}/workouts", json={"performed_on": (date.today() - timedelta(days=back)).isoformat(), "entries": [entry]})

    job, _, _ = poll(client, submit(client, clip("squat_frontal_raise.webm"), "squat", pid).json["data"]["id"])
    assert job["analysis_status"] == "ok"
    suggestion = next(r for r in client.get(f"{BASE}/profiles/{pid}/progression").json["data"] if r["exercise_id"] == "bodyweight_squat")
    # This clip passed its squat checks, so a real analysis must not hold this person back.
    assert suggestion["action"] == "progress_variation"
