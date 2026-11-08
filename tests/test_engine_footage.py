"""The real pose model on real clips. Rep counts below were confirmed by eye against the video.

Clips are freely licensed Wikimedia Commons videos kept outside Git. See scripts/get_samples.py.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from formvision.engine.media import iter_frames, normalise_video, probe_video
from formvision.engine.pipeline import analyse_photo, analyse_video
from formvision.engine.pose import MediaPipeBackend

SAMPLES = Path("data/samples/commons")
WORK = Path("data/work")

pytestmark = pytest.mark.footage


def clip(name: str) -> Path:
    path = SAMPLES / name
    if not path.exists():
        pytest.skip(f"Sample clip missing: {path}")
    return path


@pytest.fixture(scope="module")
def backend():
    return MediaPipeBackend()


def trimmed(name: str, start: float, seconds: float) -> Path:
    out = WORK / "trimmed" / f"{Path(name).stem}_{start:g}_{seconds:g}.mp4"
    if not out.exists():
        normalise_video(clip(name), out, start_s=start, max_duration_s=seconds)
    return out


def still(name: str, at_s: float) -> Path:
    from PIL import Image

    out = WORK / "stills" / f"{Path(name).stem}_{at_s:g}.jpg"
    if not out.exists():
        video = normalise_video(clip(name), WORK / "stills" / f"{Path(name).stem}.mp4")
        index = int(at_s * video.fps)
        rgb = next(rgb for i, _, rgb in iter_frames(video.path) if i == index)
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.ascontiguousarray(rgb)).save(out)
    return out


def status_of(result, check_id: str) -> str:
    return next(c for c in result.checks if c.id == check_id).status


# ------------------------------------------------------------ media


def test_standard_copy_is_browser_playable_h264(backend):
    info = normalise_video(clip("lunge_forward.webm"), WORK / "trimmed" / "h264.mp4", max_duration_s=2.0)
    import av

    with av.open(str(info.path)) as container:
        stream = container.streams.video[0]
        assert stream.codec_context.name == "h264"
        assert stream.format.name == "yuv420p"
    assert probe_video(info.path).frame_count == pytest.approx(60, abs=2)


def test_padded_row_widths_still_detect_a_person(backend):
    """Regression: at 854 px wide, decoded frames have padded rows that garbled mp.Image."""
    video = trimmed("lunge_forward.webm", 3.0, 2.0)
    sequence = backend.process_frames(iter_frames(video))
    assert sequence.width == 854
    assert sequence.detected.mean() > 0.9


# ------------------------------------------------------------ video analysis


def test_side_view_pushups(backend):
    result, _ = analyse_video(clip("pushup_interval.webm"), "pushup", backend=backend)
    assert result.view.kind == "side"
    assert result.rep_count == 6
    assert result.rep_count_confidence == "high"
    assert status_of(result, "pushup_depth") == "good"
    assert status_of(result, "pushup_lockout") == "good"


def test_side_view_squats(backend):
    result, _ = analyse_video(clip("squat_frontal_raise.webm"), "squat", backend=backend)
    assert result.view.kind == "side"
    assert result.rep_count == 6
    assert status_of(result, "squat_depth") == "good"


def test_oblique_view_counts_reps_but_refuses_joint_angle_checks(backend):
    result, _ = analyse_video(clip("squat_demo.webm"), "squat", backend=backend)
    assert result.view.kind == "oblique"
    assert result.rep_count == 2
    assert status_of(result, "squat_depth") == "could_not_assess"
    assert result.reps[0].range_of_motion_deg is None


def test_plank_hold_on_real_footage(backend):
    """The push-up clip holds a straight-arm plank between reps. No dedicated plank clip yet."""
    result, _ = analyse_video(trimmed("pushup_interval.webm", 8.5, 4.5), "plank", backend=backend)
    assert result.status == "ok"
    assert result.hold.duration_s == pytest.approx(4.5, abs=0.5)


def test_edited_footage_with_cuts_is_refused(backend):
    result, _ = analyse_video(clip("lunge_forward.webm"), "lunge", backend=backend)
    assert result.status == "could_not_assess"
    assert "camera" in result.reasons[0].lower()


def test_group_video_is_refused(backend):
    result, _ = analyse_video(trimmed("plank_group.webm", 8.0, 14.0), "plank", backend=backend)
    assert result.status == "could_not_assess"


def test_wrong_exercise_is_rejected_on_real_footage(backend):
    assert analyse_video(clip("pushup_interval.webm"), "squat", backend=backend)[0].status == "unsupported_movement"
    assert analyse_video(clip("squat_frontal_raise.webm"), "pushup", backend=backend)[0].status == "unsupported_movement"
    assert analyse_video(clip("squat_frontal_raise.webm"), "lunge", backend=backend)[0].status == "unsupported_movement"
    assert analyse_video(clip("squat_frontal_raise.webm"), "plank", backend=backend)[0].status != "ok"


# ------------------------------------------------------------ photos


def test_photo_of_squat_bottom(backend):
    result = analyse_photo(still("squat_frontal_raise.webm", 2.6), "squat", backend=backend)
    assert result.status == "ok"
    assert result.photo_phase == "bottom"
    assert status_of(result, "squat_depth") == "good"
    assert status_of(result, "squat_lockout") == "could_not_assess"


def test_photo_of_pushup_bottom(backend):
    result = analyse_photo(still("pushup_interval.webm", 6.7), "pushup", backend=backend)
    assert result.status == "ok"
    assert result.photo_phase == "bottom"


def test_unreadable_files_give_a_clear_error(tmp_path, backend):
    from formvision.engine.media import MediaError

    bad = tmp_path / "broken.mp4"
    bad.write_bytes(b"not a video")
    with pytest.raises(MediaError):
        analyse_video(bad, "squat", backend=backend, work_dir=tmp_path)
    bad_photo = tmp_path / "broken.jpg"
    bad_photo.write_bytes(b"not an image")
    with pytest.raises(MediaError):
        analyse_photo(bad_photo, "squat", backend=backend)
