"""Live sessions over HTTP: start, stream frames, finish, and the ways they can go wrong."""

from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image

import synthetic as syn
from test_api import BASE, FakeBackend, assert_error, create_person, make_app


def camera_frame(width: int = syn.WIDTH, height: int = syn.HEIGHT) -> bytes:
    buffer = io.BytesIO()
    Image.fromarray(np.full((height, width, 3), 90, dtype=np.uint8)).save(buffer, format="JPEG", quality=60)
    return buffer.getvalue()


FRAME = camera_frame()


@pytest.fixture
def app(tmp_path):
    application = make_app(tmp_path)
    yield application
    application.extensions["jobs"].shutdown()
    application.extensions["live"].shutdown()


@pytest.fixture
def client(app):
    return app.test_client()


def start(client, exercise="squat", profile_id=None):
    return client.post(f"{BASE}/live/sessions", json={"exercise": exercise, "profile_id": profile_id})


def send(client, session_id, timestamp_ms, data=FRAME):
    return client.post(f"{BASE}/live/sessions/{session_id}/frames", data={"file": (io.BytesIO(data), "frame.jpg"), "timestamp_ms": str(timestamp_ms)}, content_type="multipart/form-data")


def stream_whole_set(client, session_id, count: int) -> list[dict]:
    return [send(client, session_id, i * 33).json["data"] for i in range(count)]


def test_a_live_set_is_judged_and_saved_to_history(client):
    pid = create_person(client)
    response = start(client, profile_id=pid)
    assert response.status_code == 201
    session = response.json["data"]
    assert session["mode"] == "reps" and session["edges"] and session["frame_rate"] == 15.0

    updates = stream_whole_set(client, session["id"], len(FakeBackend().frames))
    assert all(len(u["landmarks"]) == 99 for u in updates)
    assert any(u["result"] and u["result"]["rep_count"] for u in updates)

    finished = client.post(f"{BASE}/live/sessions/{session['id']}/finish")
    assert finished.status_code == 200
    body = finished.json["data"]
    assert body["result"]["status"] == "ok" and body["result"]["rep_count"] == 5
    assert body["analysis_id"] is not None
    saved = client.get(f"{BASE}/profiles/{pid}/analyses/{body['analysis_id']}").json["data"]
    assert saved["rep_count"] == 5 and saved["pose_track"] is None


def test_without_a_profile_nothing_is_saved(client):
    session_id = start(client).json["data"]["id"]
    stream_whole_set(client, session_id, 200)
    assert client.post(f"{BASE}/live/sessions/{session_id}/finish").json["data"]["analysis_id"] is None


def test_a_finished_session_is_gone(client):
    session_id = start(client).json["data"]["id"]
    stream_whole_set(client, session_id, 90)
    client.post(f"{BASE}/live/sessions/{session_id}/finish")
    assert_error(send(client, session_id, 9_999), 404, "live_session_not_found")
    assert_error(client.post(f"{BASE}/live/sessions/{session_id}/finish"), 404, "live_session_not_found")


def test_finishing_before_any_frame_arrives_says_there_is_nothing_to_check(client):
    session_id = start(client).json["data"]["id"]
    assert_error(client.post(f"{BASE}/live/sessions/{session_id}/finish"), 409, "nothing_recorded")


def test_starting_a_session_ends_the_previous_one(client):
    first = start(client).json["data"]["id"]
    start(client)
    assert_error(send(client, first, 0), 404, "live_session_not_found")


def test_a_discarded_session_saves_nothing(client):
    pid = create_person(client)
    session_id = start(client, profile_id=pid).json["data"]["id"]
    stream_whole_set(client, session_id, 90)
    assert client.delete(f"{BASE}/live/sessions/{session_id}").status_code == 204
    assert client.get(f"{BASE}/profiles/{pid}/analyses").json["meta"]["total"] == 0
    assert_error(client.delete(f"{BASE}/live/sessions/{session_id}"), 404, "live_session_not_found")


def test_bad_frames_are_refused_clearly(client):
    session_id = start(client).json["data"]["id"]
    assert_error(send(client, session_id, 0, data=b"not an image"), 415, "unreadable_frame")
    assert_error(send(client, session_id, 0, data=b"x" * (1024 * 1024 + 1)), 413, "frame_too_large")
    bad_time = client.post(f"{BASE}/live/sessions/{session_id}/frames", data={"file": (io.BytesIO(FRAME), "f.jpg"), "timestamp_ms": "soon"}, content_type="multipart/form-data")
    assert_error(bad_time, 422, "validation_error")


def test_bad_starts_are_refused(client):
    assert_error(start(client, exercise="cartwheel"), 422, "unsupported_exercise")
    assert_error(start(client, profile_id=999), 404, "profile_not_found")


def test_an_idle_session_is_closed(tmp_path):
    application = make_app(tmp_path)
    application.extensions["live"]._idle_s = 0.0
    client = application.test_client()
    session_id = start(client).json["data"]["id"]
    assert_error(send(client, session_id, 0), 404, "live_session_not_found")
    application.extensions["jobs"].shutdown()


def test_live_routes_are_documented(client):
    paths = client.get(f"{BASE}/openapi.json").json["paths"]
    frames = paths[f"{BASE}/live/sessions/{{session_id}}/frames"]["post"]
    assert frames["requestBody"]["content"]["multipart/form-data"]["schema"]["required"] == ["file", "timestamp_ms"]
    assert f"{BASE}/live/sessions/{{session_id}}/finish" in paths
