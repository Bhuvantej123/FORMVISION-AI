"""Live sessions: frames arrive one at a time and unevenly, but are judged exactly like an upload."""

from __future__ import annotations

import numpy as np
import pytest

import synthetic as syn
from formvision.engine.exercises import get_exercise
from formvision.engine.live import LiveSession, LiveSessionClosed
from formvision.engine.pipeline import analyse_pose

CAMERA = np.zeros((syn.HEIGHT, syn.WIDTH, 3), dtype=np.uint8)  # Only its size matters to the fake stream


class FakeStream:
    def __init__(self, frames):
        self.sequence = syn.sequence_from_frames(frames)
        self.index = 0
        self.timestamps: list[int] = []
        self.closed = False

    def process(self, rgb, timestamp_ms):
        self.timestamps.append(timestamp_ms)
        i = min(self.index, self.sequence.frame_count - 1)
        self.index += 1
        return self.sequence.image[i], self.sequence.world[i], self.sequence.visibility[i]

    def close(self):
        self.closed = True


class FakeBackend:
    name = "fake"

    def __init__(self, frames):
        self.stream = FakeStream(frames)

    def open_stream(self):
        return self.stream

    def count_people(self, rgb):
        return 1


def uneven_times(count: int, seed: int = 3) -> np.ndarray:
    """Roughly 30 frames a second, but jittery, as a browser sends them."""
    steps = np.random.default_rng(seed).uniform(20.0, 47.0, count)
    return np.round(np.cumsum(steps)).astype(int)


def run(frames, exercise="squat", **kwargs):
    backend = FakeBackend(frames)
    session = LiveSession(exercise, backend, **kwargs)
    updates = [session.add_frame(CAMERA, t) for t in uneven_times(len(frames))]
    return session, backend, updates


GOOD = [syn.side_squat_frame(k) for k in syn.rep_curve(5, 172.0, 85.0)]
SHALLOW = [syn.side_squat_frame(k) for k in syn.rep_curve(5, 172.0, 135.0)]


def test_uneven_live_frames_count_the_same_reps_as_an_upload():
    batch = analyse_pose(get_exercise("squat"), syn.sequence_from_frames(GOOD), people=1, model="fake")
    session, _, _ = run(GOOD)
    live = session.finish()
    assert batch.status == live.status == "ok"
    assert live.rep_count == batch.rep_count == 5
    assert {c.id: c.status for c in live.checks}["squat_depth"] == "good"
    assert live.reasons[-1] == "Checked live from your camera. No video was recorded."


def test_every_frame_returns_its_skeleton_and_the_set_is_judged_about_once_a_second():
    session, _, updates = run(GOOD)
    assert all(len(u.landmarks) == 33 * 3 for u in updates)
    judged = [u for u in updates if u.result is not None]
    expected = session.elapsed_s  # One judgement per second, plus the first frame
    assert abs(len(judged) - (expected + 1)) <= 1.5
    assert all(u.result.series is None and u.result.pose_track is None for u in judged)


def test_shallow_reps_are_cued_as_they_finish_and_good_reps_are_not():
    _, _, shallow = run(SHALLOW)
    depth_cues = [c for u in shallow for c in u.cues if c.check_id == "squat_depth"]
    assert depth_cues, "a shallow set should get a depth cue"
    assert len(depth_cues) <= 5
    assert all(c.cue and c.rep for c in depth_cues)
    assert [c.rep for c in depth_cues] == sorted(c.rep for c in depth_cues)

    _, _, good = run(GOOD)
    assert not [c for u in good for c in u.cues if c.check_id == "squat_depth"]


def test_timestamps_reaching_the_landmarker_always_increase():
    backend = FakeBackend(GOOD)
    session = LiveSession("squat", backend)
    for t in (100, 100, 90, 140):
        session.add_frame(CAMERA, t)
    assert backend.stream.timestamps == [100, 101, 102, 140]


def test_the_session_stops_taking_frames_at_its_limit():
    _, backend, updates = run(GOOD, max_duration_s=2.0)
    assert updates[-1].limit_reached
    assert updates[-1].landmarks is None
    assert backend.stream.index < len(GOOD)


def walking(k_from: float, k_to: float, frames: int):
    """The person walking toward or away from the camera: the whole body grows or shrinks."""
    stand = syn.side_squat_frame(172.0)
    centre = np.array([syn.GROUND[0], 360.0])
    return [np.concatenate([centre + (stand[:, :2] - centre) * k, stand[:, 2:]], axis=1) for k in np.linspace(k_from, k_to, frames)]


def test_walking_to_and_from_the_camera_is_left_out_and_the_set_is_still_judged():
    # Countdown over: walk back from the laptop, do five reps, walk up to it to press Stop.
    frames = walking(3.0, 1.0, 120) + GOOD + walking(1.0, 3.0, 120)
    session, _, updates = run(frames)
    result = session.finish()
    assert result.status == "ok" and result.rep_count == 5
    assert any("Moving to and from the camera was left out" in reason for reason in result.reasons)
    # Judged as it happened too, not only at the end.
    assert any(u.result and u.result.status == "ok" and u.result.rep_count for u in updates)


def test_a_steady_session_is_judged_whole_with_nothing_left_out():
    session, _, _ = run(GOOD)
    assert not any("left out" in reason for reason in session.finish().reasons)


def test_a_session_with_nobody_in_it_is_still_refused():
    backend = FakeBackend(GOOD)
    backend.stream.sequence.image[:] = np.nan
    session = LiveSession("squat", backend)
    for t in uneven_times(90):
        session.add_frame(CAMERA, t)
    assert session.finish().status == "could_not_assess"


def test_a_finished_session_takes_no_more_frames_and_releases_the_camera_model():
    session, backend, _ = run(GOOD)
    session.finish()
    assert backend.stream.closed
    with pytest.raises(LiveSessionClosed):
        session.add_frame(CAMERA, 999_999)
