"""API behaviour with a fast fake pose backend. See test_api_integration.py for the real engine."""

from __future__ import annotations

import io
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import av
import numpy as np
import pytest
import synthetic as syn
from PIL import Image

from api import create_app
from api.docs import API_PREFIX
from formvision.engine.pose import PoseSequence

BASE = API_PREFIX


class FakeBackend:
    """Returns stick-figure poses, so job handling is tested quickly and predictably."""

    name = "fake"

    def __init__(self, frames=None, gate: threading.Event | None = None, error: Exception | None = None):
        self.frames = frames if frames is not None else [syn.side_squat_frame(k) for k in syn.rep_curve(5, 172.0, 85.0)]
        self.gate, self.error = gate, error

    def process_frames(self, frames, *, on_progress=None) -> PoseSequence:
        for index, _, _ in frames:
            if on_progress:
                on_progress(index)
        if self.gate:
            assert self.gate.wait(10)
        if self.error:
            raise self.error
        return syn.sequence_from_frames(self.frames)

    def process_image(self, rgb) -> PoseSequence:
        return syn.sequence_from_frames([syn.side_squat_frame(85.0)], noise=0.0)

    def count_people(self, rgb) -> int:
        return 1

    def open_stream(self):
        return FakeStream(syn.sequence_from_frames(self.frames))


class FakeStream:
    """Plays the backend's frames back one per call, like a camera in front of a stick figure."""

    def __init__(self, sequence: PoseSequence):
        self.sequence, self.index, self.closed = sequence, 0, False

    def process(self, rgb, timestamp_ms):
        i = min(self.index, self.sequence.frame_count - 1)
        self.index += 1
        return self.sequence.image[i], self.sequence.world[i], self.sequence.visibility[i]

    def close(self):
        self.closed = True


def tiny_video(frames: int = 15, width: int = 320, height: int = 240) -> bytes:
    buffer = io.BytesIO()
    with av.open(buffer, "w", format="mp4") as output:
        stream = output.add_stream("libx264", rate=30)
        stream.width, stream.height, stream.pix_fmt = width, height, "yuv420p"
        for i in range(frames):
            frame = av.VideoFrame.from_ndarray(np.full((height, width, 3), i * 5, dtype=np.uint8), format="rgb24")
            for packet in stream.encode(frame):
                output.mux(packet)
        for packet in stream.encode():
            output.mux(packet)
    return buffer.getvalue()


def tiny_photo() -> bytes:
    buffer = io.BytesIO()
    Image.fromarray(np.full((240, 320, 3), 120, dtype=np.uint8)).save(buffer, format="JPEG")
    return buffer.getvalue()


def make_app(tmp_path: Path, backend: FakeBackend | None = None, **config):
    settings = {"DB_PATH": str(tmp_path / "api.sqlite3"), "WORK_DIR": str(tmp_path / "work"), "TESTING": True, **config}
    return create_app(settings, backend_factory=lambda: backend or FakeBackend())


@pytest.fixture
def app(tmp_path):
    application = make_app(tmp_path)
    yield application
    application.extensions["jobs"].shutdown()


@pytest.fixture
def client(app):
    return app.test_client()


PROFILE = {"age_group": "adult", "level": "beginner", "goal": "general_fitness", "equipment": "none", "days_per_week": 3, "minutes_per_session": 40, "acknowledged_disclaimer": True}


def create_person(client, name="Asha", **changes) -> int:
    response = client.post(f"{BASE}/profiles", json={"name": name, **PROFILE, **changes})
    assert response.status_code == 201, response.json
    return response.json["data"]["id"]


def assert_error(response, status: int, code: str):
    assert response.status_code == status, response.json
    assert set(response.json) == {"error"}
    assert response.json["error"]["code"] == code
    assert response.json["error"]["message"]


def upload(client, content=None, name="clip.mp4", exercise="squat", profile_id=None):
    data = {"file": (io.BytesIO(tiny_video() if content is None else content), name), "exercise": exercise}
    if profile_id is not None:
        data["profile_id"] = str(profile_id)
    return client.post(f"{BASE}/analysis/jobs", data=data, content_type="multipart/form-data")


def finish(app, client, response):
    """Wait for a background job, then return its final JSON."""
    assert response.status_code == 202, response.json
    job_id = response.json["data"]["id"]
    app.extensions["jobs"].wait(job_id, timeout=30)
    return client.get(f"{BASE}/analysis/jobs/{job_id}").json["data"]


def files_under(path: Path) -> list[Path]:
    return [p for p in path.rglob("*") if p.is_file()]


# ------------------------------------------------------------ profiles


def test_create_get_update_delete_profile(client):
    pid = create_person(client, limitations=["knee"])
    assert client.get(f"{BASE}/profiles/{pid}").json["data"]["profile"]["limitations"] == ["knee"]
    assert [p["id"] for p in client.get(f"{BASE}/profiles").json["data"]] == [pid]
    updated = client.put(f"{BASE}/profiles/{pid}", json={**PROFILE, "level": "advanced"})
    assert updated.status_code == 200 and updated.json["data"]["profile"]["level"] == "advanced"
    assert updated.json["data"]["name"] == "Asha"
    assert client.delete(f"{BASE}/profiles/{pid}").status_code == 204
    assert_error(client.get(f"{BASE}/profiles/{pid}"), 404, "profile_not_found")


@pytest.mark.parametrize("change,field", [
    ({"age_group": "child"}, "age_group"),
    ({"level": "expert"}, "level"),
    ({"days_per_week": 9}, "days_per_week"),
    ({"minutes_per_session": 5}, "minutes_per_session"),
    ({"limitations": ["elbow"]}, "limitations.0"),
    ({"limitation": ["knee"]}, "limitation"),
    ({"name": "   "}, "name"),
])
def test_invalid_profiles_are_rejected_naming_the_field(client, change, field):
    response = client.post(f"{BASE}/profiles", json={"name": "Asha", **PROFILE, **change})
    assert_error(response, 422, "validation_error")
    assert field in [d["field"] for d in response.json["error"]["details"]]


def test_duplicate_name_conflicts(client):
    create_person(client)
    assert_error(client.post(f"{BASE}/profiles", json={"name": "Asha", **PROFILE}), 409, "duplicate_profile")


def test_bad_json_and_unknown_routes_use_the_same_error_shape(client):
    assert_error(client.post(f"{BASE}/profiles", data="{nope", content_type="application/json"), 400, "invalid_json")
    assert_error(client.get(f"{BASE}/nothing-here"), 404, "not_found")
    assert_error(client.patch(f"{BASE}/profiles"), 405, "method_not_allowed")
    assert_error(client.get(f"{BASE}/profiles/abc"), 404, "not_found")


# ------------------------------------------------------------ plans and safety


def test_plan_is_generated_saved_and_keeps_safety_notices(client):
    pid = create_person(client, age_group="senior")
    assert_error(client.get(f"{BASE}/profiles/{pid}/plan"), 404, "plan_not_found")
    created = client.post(f"{BASE}/profiles/{pid}/plan")
    assert created.status_code == 201
    plan = created.json["data"]["plan"]
    assert len(plan["sessions"]) == 3
    notices = " ".join(plan["notices"])
    assert "not a substitute" in notices and "doctor" in notices
    assert all(s["warm_up"] and s["cool_down"] for s in plan["sessions"])
    assert client.get(f"{BASE}/profiles/{pid}/plan").json["data"]["plan"] == plan


def test_plan_is_refused_until_safety_notice_is_accepted(client):
    pid = create_person(client, acknowledged_disclaimer=False)
    assert_error(client.post(f"{BASE}/profiles/{pid}/plan"), 403, "safety_acceptance_required")


def test_teen_plan_needs_adult_supervision_confirmed(client):
    pid = create_person(client, age_group="teen")
    assert_error(client.post(f"{BASE}/profiles/{pid}/plan"), 403, "safety_acceptance_required")
    client.put(f"{BASE}/profiles/{pid}", json={**PROFILE, "age_group": "teen", "adult_supervision_confirmed": True})
    response = client.post(f"{BASE}/profiles/{pid}/plan")
    assert response.status_code == 201
    assert "adult supervising" in " ".join(response.json["data"]["plan"]["notices"])


def test_limitations_reach_the_plan_through_the_api(client):
    pid = create_person(client, limitations=["knee"], minutes_per_session=60)
    plan = client.post(f"{BASE}/profiles/{pid}/plan").json["data"]["plan"]
    ids = {i["exercise_id"] for s in plan["sessions"] for i in s["items"]}
    assert "bodyweight_squat" not in ids and "sit_to_stand" in ids


def test_plan_is_marked_out_of_date_after_a_profile_change(client):
    pid = create_person(client)
    client.post(f"{BASE}/profiles/{pid}/plan")
    assert client.get(f"{BASE}/profiles/{pid}/plan").json["data"]["up_to_date"] is True
    client.put(f"{BASE}/profiles/{pid}", json={**PROFILE, "limitations": ["knee"]})
    assert client.get(f"{BASE}/profiles/{pid}/plan").json["data"]["up_to_date"] is False


# ------------------------------------------------------------ library and options


def test_exercise_library_filters_and_full_detail(client):
    everything = client.get(f"{BASE}/exercises").json["data"]
    assert len(everything) >= 30
    assert all(e["suitable"] is None for e in everything)
    balance = client.get(f"{BASE}/exercises?category=balance").json["data"]
    assert balance and all(e["category"] == "balance" for e in balance)
    checked = client.get(f"{BASE}/exercises?form_check=true").json["data"]
    assert checked and all(e["form_check"] for e in checked)
    detail = client.get(f"{BASE}/exercises/pushup").json["data"]
    assert detail["steps"] and detail["breathing"] and detail["common_mistakes"] and detail["safety_tips"]
    assert_error(client.get(f"{BASE}/exercises/nope"), 404, "exercise_not_found")
    assert_error(client.get(f"{BASE}/exercises?category=nope"), 422, "validation_error")


def test_library_marks_suitability_for_a_person(client):
    pid = create_person(client, age_group="senior", limitations=["knee"])
    exercises = {e["id"]: e for e in client.get(f"{BASE}/exercises?profile_id={pid}").json["data"]}
    assert exercises["jump_squat"]["suitable"] is False
    assert exercises["bodyweight_squat"]["suitable"] is False
    assert exercises["sit_to_stand"]["suitable"] is True


def test_routines_and_form_options(client):
    assert any(r["kind"] == "cool_down" and r["gentle"] for r in client.get(f"{BASE}/routines").json["data"])
    options = client.get(f"{BASE}/options").json["data"]
    assert {"teen", "senior"} <= {o["value"] for o in options["age_groups"]}
    assert "child" not in {o["value"] for o in options["age_groups"]}
    assert options["days_per_week"] == [1, 7]
    assert "not a substitute" in options["disclaimer"]


def test_catalog_states_limits_honestly(client):
    catalog = client.get(f"{BASE}/analysis/catalog").json["data"]
    assert {e["id"] for e in catalog["exercises"]} == {"squat", "pushup", "plank", "lunge"}
    assert "Lower-back rounding" in catalog["not_measurable"]
    assert "mp4" in catalog["video_types"] and catalog["max_upload_mb"] > 0


# ------------------------------------------------------------ workouts, progress and progression


def log_body(day: date, exercise="bodyweight_squat", amounts=(12, 12), low=8, high=12, **entry) -> dict:
    return {"performed_on": day.isoformat(), "entries": [{"exercise_id": exercise, "unit": "reps", "amounts": list(amounts), "target_sets": 2, "target_low": low, "target_high": high, "effort": "ok", **entry}]}


def test_empty_progress_invents_nothing(client):
    pid = create_person(client)
    data = client.get(f"{BASE}/profiles/{pid}/progress").json["data"]
    assert data["has_data"] is False and data["total_workouts"] == 0
    assert data["exercises"] == [] and data["form"] == []


def test_workout_logging_and_paged_history(client):
    pid = create_person(client)
    today = date.today()
    for back in (3, 2, 1):
        assert client.post(f"{BASE}/profiles/{pid}/workouts", json=log_body(today - timedelta(days=back))).status_code == 201
    page = client.get(f"{BASE}/profiles/{pid}/workouts?limit=2").json
    assert page["meta"] == {"total": 3, "limit": 2, "offset": 0}
    assert [w["performed_on"] for w in page["data"]] == [(today - timedelta(days=1)).isoformat(), (today - timedelta(days=2)).isoformat()]
    assert len(client.get(f"{BASE}/profiles/{pid}/workouts?limit=2&offset=2").json["data"]) == 1
    assert_error(client.get(f"{BASE}/profiles/{pid}/workouts?limit=0"), 422, "validation_error")
    summary = client.get(f"{BASE}/profiles/{pid}/progress").json["data"]
    assert summary["total_workouts"] == 3 and summary["exercises"][0]["best_set"] == 12


def test_invalid_workouts_are_rejected(client):
    pid = create_person(client)
    today = date.today()
    url = f"{BASE}/profiles/{pid}/workouts"
    assert_error(client.post(url, json=log_body(today + timedelta(days=1))), 422, "validation_error")
    assert_error(client.post(url, json=log_body(today, exercise="nope")), 422, "validation_error")
    assert_error(client.post(url, json=log_body(today, amounts=(-5,))), 422, "validation_error")
    assert_error(client.post(url, json=log_body(today, low=12, high=8)), 422, "validation_error")
    assert_error(client.post(url, json=log_body(today, effort="meh")), 422, "validation_error")
    assert_error(client.post(url, json={"performed_on": today.isoformat(), "entries": []}), 422, "validation_error")
    assert client.get(url).json["meta"]["total"] == 0


def test_a_logged_workout_can_be_removed(client):
    pid = create_person(client)
    workout = client.post(f"{BASE}/profiles/{pid}/workouts", json=log_body(date.today())).json["data"]
    assert client.delete(f"{BASE}/profiles/{pid}/workouts/{workout['id']}").status_code == 204
    assert_error(client.delete(f"{BASE}/profiles/{pid}/workouts/{workout['id']}"), 404, "workout_not_found")


def test_one_persons_data_is_not_reachable_through_another(client):
    asha, ben = create_person(client), create_person(client, name="Ben")
    workout = client.post(f"{BASE}/profiles/{asha}/workouts", json=log_body(date.today())).json["data"]
    assert_error(client.delete(f"{BASE}/profiles/{ben}/workouts/{workout['id']}"), 404, "workout_not_found")
    assert client.get(f"{BASE}/profiles/{ben}/workouts").json["meta"]["total"] == 0


def test_progression_flow_only_accepts_current_suggestions(client):
    pid = create_person(client, minutes_per_session=60)
    assert_error(client.get(f"{BASE}/profiles/{pid}/progression"), 404, "plan_not_found")
    client.post(f"{BASE}/profiles/{pid}/plan")

    accept = f"{BASE}/profiles/{pid}/progression/accept"
    before = {r["exercise_id"]: r for r in client.get(f"{BASE}/profiles/{pid}/progression").json["data"]}
    assert before["bodyweight_squat"]["action"] == "not_enough_data"
    assert_error(client.post(accept, json={"exercise_id": "bodyweight_squat", "next_exercise_id": "pause_squat"}), 409, "not_recommended")

    plan = client.get(f"{BASE}/profiles/{pid}/plan").json["data"]["plan"]
    item = next(i for i in plan["sessions"][0]["items"] if i["exercise_id"] == "bodyweight_squat")
    for back in (2, 1):
        client.post(f"{BASE}/profiles/{pid}/workouts", json=log_body(date.today() - timedelta(days=back), amounts=[item["high"]] * item["sets"], low=item["low"], high=item["high"]))
    after = {r["exercise_id"]: r for r in client.get(f"{BASE}/profiles/{pid}/progression").json["data"]}
    suggestion = after["bodyweight_squat"]
    assert suggestion["action"] == "progress_variation"

    assert_error(client.post(accept, json={"exercise_id": "bodyweight_squat", "next_exercise_id": "barbell_back_squat"}), 409, "not_recommended")
    accepted = client.post(accept, json={"exercise_id": "bodyweight_squat", "next_exercise_id": suggestion["next_exercise_id"]})
    assert accepted.status_code == 200
    ids = {i["exercise_id"] for s in accepted.json["data"]["plan"]["sessions"] for i in s["items"]}
    assert suggestion["next_exercise_id"] in ids and "bodyweight_squat" not in ids


def test_pain_advises_a_doctor_through_the_api(client):
    pid = create_person(client, minutes_per_session=60)
    client.post(f"{BASE}/profiles/{pid}/plan")
    client.post(f"{BASE}/profiles/{pid}/workouts", json=log_body(date.today(), pain=True))
    item = next(r for r in client.get(f"{BASE}/profiles/{pid}/progression").json["data"] if r["exercise_id"] == "bodyweight_squat")
    assert item["action"] == "step_back" and item["consult_doctor"] is True


# ------------------------------------------------------------ analysis jobs


def test_video_job_completes_saves_history_and_serves_results(app, client):
    pid = create_person(client)
    response = upload(client, profile_id=pid)
    assert response.json["data"]["status"] in ("queued", "running", "completed")
    job = finish(app, client, response)
    assert job["status"] == "completed" and job["analysis_status"] == "ok" and job["progress"] == 1.0
    assert job["analysis_id"] is not None

    result = client.get(job["result_url"]).json["data"]
    assert result["rep_count"] == 5 and result["pose_track"]["frames"] and result["series"]["timestamps_ms"]
    assert "not a substitute" in result["disclaimer"]

    saved = client.get(f"{BASE}/profiles/{pid}/analyses").json
    assert saved["meta"]["total"] == 1 and saved["data"][0]["rep_count"] == 5
    detail = client.get(f"{BASE}/profiles/{pid}/analyses/{job['analysis_id']}").json["data"]
    assert detail["rep_count"] == 5 and detail["series"] is None and detail["pose_track"] is None
    summary = client.get(f"{BASE}/profiles/{pid}/progress").json["data"]
    assert summary["form"][0]["points"][0]["rep_count"] == 5


def test_job_without_a_profile_saves_nothing(app, client):
    job = finish(app, client, upload(client))
    assert job["status"] == "completed" and job["analysis_id"] is None


def test_clip_that_cannot_be_judged_is_a_completed_job_saying_so(tmp_path):
    still = [syn.side_squat_frame(170.0) for _ in range(150)]
    application = make_app(tmp_path, FakeBackend(frames=still))
    client = application.test_client()
    job = finish(application, client, upload(client))
    assert job["status"] == "completed" and job["analysis_status"] == "could_not_assess"
    result = client.get(job["result_url"]).json["data"]
    assert result["rep_count"] == 0 and result["reasons"] and result["guidance"]
    application.extensions["jobs"].shutdown()


def test_photo_job_serves_a_jpeg_and_a_single_frame_track(app, client):
    job = finish(app, client, upload(client, tiny_photo(), "pose.jpg"))
    assert job["media_type"] == "photo" and job["status"] == "completed"
    result = client.get(job["result_url"]).json["data"]
    assert result["photo_phase"] == "bottom" and len(result["pose_track"]["frames"]) == 1
    media = client.get(job["media_url"])
    assert media.status_code == 200 and media.mimetype == "image/jpeg"


def test_video_supports_range_requests_for_seeking(app, client):
    job = finish(app, client, upload(client))
    full = client.get(job["media_url"])
    assert full.status_code == 200 and full.mimetype == "video/mp4"
    part = client.get(job["media_url"], headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.data) == 100 and part.data == full.data[:100]
    assert full.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("name,code,status", [("notes.txt", "unsupported_file_type", 415), ("photo.heic", "unsupported_file_type", 415)])
def test_unsupported_files_are_refused_before_any_work(app, client, tmp_path, name, code, status):
    assert_error(upload(client, b"data", name), status, code)
    assert files_under(tmp_path / "work") == []


def test_missing_or_empty_upload_and_bad_exercise(app, client, tmp_path):
    assert_error(client.post(f"{BASE}/analysis/jobs", data={"exercise": "squat"}, content_type="multipart/form-data"), 422, "file_required")
    assert_error(upload(client, b""), 422, "empty_file")
    assert_error(upload(client, exercise="row"), 422, "unsupported_exercise")
    assert files_under(tmp_path / "work") == []


def test_bad_profile_on_upload(client):
    assert_error(upload(client, profile_id=999), 404, "profile_not_found")
    data = {"file": (io.BytesIO(b"x"), "a.mp4"), "exercise": "squat", "profile_id": "abc"}
    assert_error(client.post(f"{BASE}/analysis/jobs", data=data, content_type="multipart/form-data"), 422, "validation_error")


def test_analysis_for_a_person_needs_safety_acceptance(client):
    no_notice = create_person(client, acknowledged_disclaimer=False)
    assert_error(upload(client, profile_id=no_notice), 403, "safety_acceptance_required")
    teen = create_person(client, name="Teen", age_group="teen")
    assert_error(upload(client, profile_id=teen), 403, "safety_acceptance_required")


def test_corrupt_video_fails_clearly_and_keeps_no_files(app, client, tmp_path):
    job = finish(app, client, upload(client, b"this is not a video at all"))
    assert job["status"] == "failed" and job["error"]["code"] == "unreadable_media"
    assert_error(client.get(f"{BASE}/analysis/jobs/{job['id']}/result"), 409, "job_failed")
    assert files_under(tmp_path / "work") == []


def test_unexpected_engine_failure_hides_internals(tmp_path):
    application = make_app(tmp_path, FakeBackend(error=RuntimeError("secret path C:/internal")))
    client = application.test_client()
    job = finish(application, client, upload(client))
    assert job["status"] == "failed" and job["error"]["code"] == "analysis_failed"
    assert "secret" not in str(job)
    assert files_under(tmp_path / "work") == []
    application.extensions["jobs"].shutdown()


def test_missing_model_gives_a_clear_failure(tmp_path):
    def no_model():
        raise FileNotFoundError("model")

    application = create_app({"DB_PATH": str(tmp_path / "a.sqlite3"), "WORK_DIR": str(tmp_path / "work")}, backend_factory=no_model)
    client = application.test_client()
    job = finish(application, client, upload(client))
    assert job["error"]["code"] == "analysis_unavailable"
    application.extensions["jobs"].shutdown()


def test_unknown_job(client):
    for suffix in ("", "/result", "/media"):
        assert_error(client.get(f"{BASE}/analysis/jobs/nope{suffix}"), 404, "job_not_found")
    assert_error(client.delete(f"{BASE}/analysis/jobs/nope"), 404, "job_not_found")


# ------------------------------------------------------------ background behaviour


def test_upload_returns_before_analysis_finishes_and_polling_keeps_working(tmp_path):
    gate = threading.Event()
    application = make_app(tmp_path, FakeBackend(gate=gate))
    client = application.test_client()
    response = upload(client)
    assert response.status_code == 202
    job_id = response.json["data"]["id"]
    try:
        assert client.get(f"{BASE}/analysis/jobs/{job_id}").json["data"]["status"] in ("queued", "running")
        assert client.get(f"{BASE}/health").status_code == 200
        assert client.get(f"{BASE}/exercises").status_code == 200
        assert_error(client.get(f"{BASE}/analysis/jobs/{job_id}/result"), 409, "job_not_finished")
    finally:
        gate.set()
    application.extensions["jobs"].wait(job_id, timeout=30)
    assert client.get(f"{BASE}/analysis/jobs/{job_id}").json["data"]["status"] == "completed"
    application.extensions["jobs"].shutdown()


def test_queue_limit_refuses_extra_work_and_keeps_no_upload(tmp_path):
    gate = threading.Event()
    application = make_app(tmp_path, FakeBackend(gate=gate), MAX_PENDING_JOBS=2)
    client = application.test_client()
    try:
        first, second = upload(client), upload(client)
        assert first.status_code == 202 and second.status_code == 202
        assert_error(upload(client), 429, "queue_full")
        job_folders = [p for p in (tmp_path / "work" / "jobs").iterdir()]
        assert {p.name for p in job_folders} == {first.json["data"]["id"], second.json["data"]["id"]}
        assert client.get(f"{BASE}/health").json["data"]["jobs_pending"] == 2
    finally:
        gate.set()
    application.extensions["jobs"].shutdown()


def test_running_job_cannot_be_deleted(tmp_path):
    gate = threading.Event()
    application = make_app(tmp_path, FakeBackend(gate=gate))
    client = application.test_client()
    job_id = upload(client).json["data"]["id"]
    try:
        for _ in range(200):
            if client.get(f"{BASE}/analysis/jobs/{job_id}").json["data"]["status"] == "running":
                break
            threading.Event().wait(0.01)
        assert_error(client.delete(f"{BASE}/analysis/jobs/{job_id}"), 409, "job_running")
    finally:
        gate.set()
    application.extensions["jobs"].shutdown()


def test_profile_deleted_during_analysis_saves_nothing(tmp_path):
    gate = threading.Event()
    application = make_app(tmp_path, FakeBackend(gate=gate))
    client = application.test_client()
    pid = create_person(client)
    job_id = upload(client, profile_id=pid).json["data"]["id"]
    assert client.delete(f"{BASE}/profiles/{pid}").status_code == 204
    gate.set()
    application.extensions["jobs"].wait(job_id, timeout=30)
    job = client.get(f"{BASE}/analysis/jobs/{job_id}").json["data"]
    assert job["status"] == "completed" and job["analysis_id"] is None
    application.extensions["jobs"].shutdown()


# ------------------------------------------------------------ uploaded videos are never kept


def test_original_upload_is_deleted_and_only_the_replay_copy_remains(app, client, tmp_path):
    finish(app, client, upload(client))
    remaining = files_under(tmp_path / "work")
    assert len(remaining) == 1 and remaining[0].suffix == ".mp4" and not remaining[0].name.startswith("upload")
    assert "pose" not in str(remaining[0])


def test_database_holds_no_video_data(app, client, tmp_path):
    pid = create_person(client)
    finish(app, client, upload(client, profile_id=pid))
    assert (tmp_path / "api.sqlite3").stat().st_size < 200_000
    import sqlite3

    with sqlite3.connect(tmp_path / "api.sqlite3") as connection:
        stored = connection.execute("SELECT result FROM analyses").fetchone()[0]
    assert "pose_track" not in stored and "timestamps_ms" not in stored


def test_client_can_delete_the_replay_copy_at_once_and_history_stays(app, client, tmp_path):
    pid = create_person(client)
    job = finish(app, client, upload(client, profile_id=pid))
    assert client.delete(f"{BASE}/analysis/jobs/{job['id']}").status_code == 204
    assert files_under(tmp_path / "work") == []
    assert_error(client.get(job["media_url"]), 404, "job_not_found")
    assert client.get(f"{BASE}/profiles/{pid}/analyses").json["meta"]["total"] == 1


def test_expired_jobs_lose_their_files(app, client, tmp_path):
    job = finish(app, client, upload(client))
    manager = app.extensions["jobs"]
    assert manager.purge_expired() == 0 and files_under(tmp_path / "work")
    assert manager.purge_expired(datetime.now(timezone.utc) + timedelta(hours=2)) == 1
    assert files_under(tmp_path / "work") == []
    assert_error(client.get(f"{BASE}/analysis/jobs/{job['id']}"), 404, "job_not_found")


def test_restart_removes_leftover_files(tmp_path):
    first = make_app(tmp_path)
    leftover = tmp_path / "work" / "jobs" / "old" / "upload.mp4"
    leftover.parent.mkdir(parents=True)
    leftover.write_bytes(b"someone's video")
    second = make_app(tmp_path)
    assert not leftover.exists()
    first.extensions["jobs"].shutdown()
    second.extensions["jobs"].shutdown()


def test_shutdown_removes_all_temporary_media(tmp_path):
    application = make_app(tmp_path)
    client = application.test_client()
    finish(application, client, upload(client))
    application.extensions["jobs"].shutdown()
    assert files_under(tmp_path / "work") == []


def test_client_filename_is_never_used_on_disk(app, client, tmp_path):
    job = finish(app, client, upload(client, name="../../evil name.mp4"))
    assert job["status"] == "completed"
    assert not (tmp_path / "evil name.mp4").exists()
    assert all("evil" not in str(p) for p in files_under(tmp_path))


def test_oversized_upload_is_refused(tmp_path):
    application = make_app(tmp_path, MAX_CONTENT_LENGTH=1024)
    client = application.test_client()
    assert_error(upload(client, b"x" * 5000), 413, "file_too_large")
    assert files_under(tmp_path / "work") == []
    application.extensions["jobs"].shutdown()


# ------------------------------------------------------------ serving the frontend


@pytest.fixture
def site(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>app</title>", encoding="utf-8")
    (dist / "assets" / "app-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("private", encoding="utf-8")
    application = make_app(tmp_path, WEB_DIST=str(dist))
    yield application.test_client()
    application.extensions["jobs"].shutdown()


def test_app_routes_get_the_page_and_assets_are_served(site):
    for path in ("/", "/plan", "/check/jobs/abc/result"):
        response = site.get(path)
        assert response.status_code == 200 and b"<title>app</title>" in response.data, path
        assert response.headers["Cache-Control"] == "no-cache"
    asset = site.get("/assets/app-abc123.js")
    assert asset.status_code == 200 and "max-age=31536000" in asset.headers["Cache-Control"]
    assert site.get("/favicon.svg").status_code == 200


def test_missing_assets_are_not_answered_with_the_page(site):
    assert site.get("/assets/gone.js").status_code == 404
    assert site.get("/missing.png").status_code == 404


def test_api_errors_stay_json_with_the_frontend_present(site):
    assert_error(site.get(f"{BASE}/nothing-here"), 404, "not_found")
    assert_error(site.get("/api"), 404, "not_found")
    assert site.get(f"{BASE}/health").status_code == 200


def test_files_outside_the_build_cannot_be_reached(site):
    for path in ("/../secret.txt", "/assets/../../secret.txt", "/%2e%2e/secret.txt"):
        response = site.get(path)
        assert b"private" not in response.data, path


def test_clear_message_when_the_frontend_is_not_built(tmp_path):
    application = make_app(tmp_path, WEB_DIST=str(tmp_path / "nothing"))
    assert_error(application.test_client().get("/"), 404, "frontend_not_built")
    application.extensions["jobs"].shutdown()


def test_committed_openapi_matches_the_code():
    """The frontend's types are generated from web/openapi.json, so it must not drift from the API."""
    import json

    from api.docs import openapi_document

    committed = json.loads((Path(__file__).resolve().parents[1] / "web" / "openapi.json").read_text(encoding="utf-8"))
    assert committed == json.loads(json.dumps(openapi_document())), "Run `npm run gen:api` in the web folder."


# ------------------------------------------------------------ documentation and independence


def test_every_route_is_documented(app, client):
    document = client.get(f"{BASE}/openapi.json").json
    assert document["openapi"].startswith("3.")
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith(BASE) or rule.rule.endswith("openapi.json"):
            continue
        path = rule.rule.replace("<int:", "{").replace("<", "{").replace(">", "}")
        assert path in document["paths"], path
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            operation = document["paths"][path][method.lower()]
            assert operation["summary"] and operation["responses"]


def test_document_references_resolve(client):
    document = client.get(f"{BASE}/openapi.json").json
    schemas = document["components"]["schemas"]
    assert {"AnalysisResult", "Plan", "ErrorEnvelope", "JobOut"} <= set(schemas)

    def walk(node):
        if isinstance(node, dict):
            if "$ref" in node:
                assert node["$ref"].split("/")[-1] in schemas, node["$ref"]
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(document)


def test_health_reports_real_state(client):
    data = client.get(f"{BASE}/health").json["data"]
    assert data["database_available"] is True and data["jobs_pending"] == 0
    assert data["status"] == ("ok" if data["pose_model_available"] else "degraded")


def test_core_never_imports_a_web_or_ui_framework():
    import re

    root = Path(__file__).resolve().parents[1] / "formvision"
    pattern = re.compile(r"^\s*(?:import|from)\s+(flask|streamlit|werkzeug|waitress|pandas|api)\b", re.MULTILINE)
    offenders = [str(path) for path in root.rglob("*.py") if pattern.search(path.read_text(encoding="utf-8"))]
    assert offenders == []
