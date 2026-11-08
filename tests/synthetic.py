"""Build stick-figure pose sequences with known angles and deliberate faults.

These prove the measurement and rule logic. They say nothing about the pose model's accuracy,
which only real footage can test.
"""

from __future__ import annotations

import numpy as np

from formvision.engine.landmarks import LM
from formvision.engine.pose import PoseSequence

WIDTH, HEIGHT = 1280, 720
SHIN, THIGH, TORSO = 150.0, 160.0, 220.0
GROUND = (620.0, 640.0)


def _polar(origin: np.ndarray, length: float, degrees: float) -> np.ndarray:
    return origin + length * np.array([np.cos(np.radians(degrees)), np.sin(np.radians(degrees))])


def _set(frame: np.ndarray, name: str, left: np.ndarray, right: np.ndarray | None = None) -> None:
    frame[LM[f"LEFT_{name}"]] = left
    frame[LM[f"RIGHT_{name}"]] = left if right is None else right


def _fill_extras(frame: np.ndarray) -> None:
    """Face and hand points are not measured. Place them plausibly so nothing is NaN."""
    face = frame[LM.LEFT_SHOULDER] + [25.0, -70.0]
    frame[:11] = face
    frame[17:23:2] = frame[LM.LEFT_WRIST]
    frame[18:23:2] = frame[LM.RIGHT_WRIST]


def side_leg(knee_angle: float, ankle: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return knee and hip for a side-on leg with the requested knee angle."""
    shin_tilt = (180.0 - knee_angle) * 0.35
    knee = ankle + SHIN * np.array([np.sin(np.radians(shin_tilt)), -np.cos(np.radians(shin_tilt))])
    to_ankle = np.degrees(np.arctan2(np.cos(np.radians(shin_tilt)), -np.sin(np.radians(shin_tilt))))
    return knee, _polar(knee, THIGH, to_ankle + knee_angle)


def side_squat_frame(knee_angle: float, lean: float = 20.0, heel_lift: float = 0.0) -> np.ndarray:
    frame = np.zeros((33, 2))
    ankle = np.array(GROUND)
    knee, hip = side_leg(knee_angle, ankle)
    shoulder = hip + TORSO * np.array([np.sin(np.radians(lean)), -np.cos(np.radians(lean))])
    offset = np.array([4.0, -2.0])
    _set(frame, "ANKLE", ankle, ankle + offset)
    _set(frame, "KNEE", knee, knee + offset)
    _set(frame, "HIP", hip, hip + offset)
    _set(frame, "SHOULDER", shoulder, shoulder + offset)
    elbow = shoulder + [60.0, 80.0]
    wrist = elbow + [80.0, 10.0]
    _set(frame, "ELBOW", elbow, elbow + offset)
    _set(frame, "WRIST", wrist, wrist + offset)
    heel = ankle + [-25.0, 15.0 - heel_lift * SHIN]
    toe = ankle + [50.0, 15.0]
    _set(frame, "HEEL", heel, heel + offset)
    _set(frame, "FOOT", toe, toe + offset)
    _fill_extras(frame)
    return frame


def front_squat_frame(drop: float, knee_gap: float = 1.1, hip_shift: float = 0.0) -> np.ndarray:
    """Facing the camera. drop runs 0 (standing) to 1 (bottom). knee_gap is knee span / ankle span."""
    frame = np.zeros((33, 2))
    cx, ground = 640.0, 640.0
    ankle_half = 70.0
    hip_y = ground - 310.0 + 150.0 * drop
    knee_y = ground - 150.0
    current_gap = 1.0 + (knee_gap - 1.0) * drop
    shift = hip_shift * 2 * ankle_half * drop
    _set(frame, "ANKLE", np.array([cx + ankle_half, ground]), np.array([cx - ankle_half, ground]))
    _set(frame, "KNEE", np.array([cx + ankle_half * current_gap, knee_y]), np.array([cx - ankle_half * current_gap, knee_y]))
    _set(frame, "HIP", np.array([cx + 55.0 + shift, hip_y]), np.array([cx - 55.0 + shift, hip_y]))
    shoulder_y = hip_y - TORSO
    _set(frame, "SHOULDER", np.array([cx + 100.0 + shift, shoulder_y]), np.array([cx - 100.0 + shift, shoulder_y]))
    _set(frame, "ELBOW", np.array([cx + 120.0, shoulder_y + 100.0]), np.array([cx - 120.0, shoulder_y + 100.0]))
    _set(frame, "WRIST", np.array([cx + 120.0, shoulder_y + 190.0]), np.array([cx - 120.0, shoulder_y + 190.0]))
    _set(frame, "HEEL", np.array([cx + ankle_half, ground + 12.0]), np.array([cx - ankle_half, ground + 12.0]))
    _set(frame, "FOOT", np.array([cx + ankle_half + 10.0, ground + 22.0]), np.array([cx - ankle_half - 10.0, ground + 22.0]))
    _fill_extras(frame)
    return frame


def pushup_frame(elbow_angle: float, sag: float = 0.0) -> np.ndarray:
    """Side-on, nearly horizontal body. sag bends the body at the hips: positive hips low, negative hips high."""
    frame = np.zeros((33, 2))
    upper, fore = 110.0, 110.0
    wrist = np.array([300.0, 620.0])
    elbow = _polar(wrist, fore, -90.0 - (180.0 - elbow_angle) / 2.0)
    shoulder = _polar(elbow, upper, -90.0 + (180.0 - elbow_angle) / 2.0)
    ankle = np.array([300.0 + 580.0, 620.0])
    # Place the hip on the shoulder-ankle line, then push it perpendicular to the line.
    half = np.linalg.norm(ankle - shoulder) / 2.0
    hip = (shoulder + ankle) / 2.0 + np.array([0.0, half * np.tan(np.radians(sag / 2.0))])
    knee = (hip + ankle) / 2.0
    offset = np.array([3.0, -2.0])
    _set(frame, "WRIST", wrist, wrist + offset)
    _set(frame, "ELBOW", elbow, elbow + offset)
    _set(frame, "SHOULDER", shoulder, shoulder + offset)
    _set(frame, "HIP", hip, hip + offset)
    _set(frame, "KNEE", knee, knee + offset)
    _set(frame, "ANKLE", ankle, ankle + offset)
    heel = ankle + [18.0, -8.0]
    toe = ankle + [-5.0, 22.0]
    _set(frame, "HEEL", heel, heel + offset)
    _set(frame, "FOOT", toe, toe + offset)
    _fill_extras(frame)
    return frame


def lunge_frame(front_knee: float, rear_knee: float, lean: float = 5.0, stride: float = 300.0) -> np.ndarray:
    """Side-on split stance with both knee angles set independently."""
    frame = np.zeros((33, 2))
    front_ankle = np.array([760.0, 640.0])
    front_knee_xy, hip = side_leg(front_knee, front_ankle)
    rear_ankle = np.array([front_ankle[0] - stride, 640.0])
    # Solve the rear knee so it bends by the requested angle between this hip and ankle.
    span = np.linalg.norm(hip - rear_ankle)
    upper, lower = THIGH, SHIN
    span = min(span, upper + lower - 1.0)
    along = (span**2 + upper**2 - lower**2) / (2.0 * span)
    across = np.sqrt(max(0.0, upper**2 - along**2))
    direction = (rear_ankle - hip) / np.linalg.norm(rear_ankle - hip)
    normal = np.array([direction[1], -direction[0]])
    rear_knee_xy = hip + direction * along + normal * across * (1.0 if rear_knee < 175.0 else 0.0)
    shoulder = hip + TORSO * np.array([np.sin(np.radians(lean)), -np.cos(np.radians(lean))])
    _set(frame, "ANKLE", front_ankle, rear_ankle)
    _set(frame, "KNEE", front_knee_xy, rear_knee_xy)
    _set(frame, "HIP", hip, hip + [2.0, -1.0])
    _set(frame, "SHOULDER", shoulder, shoulder + [3.0, -1.0])
    _set(frame, "ELBOW", shoulder + [10.0, 110.0], shoulder + [13.0, 110.0])
    _set(frame, "WRIST", shoulder + [15.0, 210.0], shoulder + [18.0, 210.0])
    _set(frame, "HEEL", front_ankle + [-25.0, 15.0], rear_ankle + [-25.0, 15.0])
    _set(frame, "FOOT", front_ankle + [50.0, 15.0], rear_ankle + [30.0, 18.0])
    _fill_extras(frame)
    return frame


def sequence_from_frames(frames: list[np.ndarray], fps: float = 30.0, *, seed: int = 7, noise: float = 0.5) -> PoseSequence:
    """Wrap pixel frames in a PoseSequence, with a little landmark noise like a real model."""
    rng = np.random.default_rng(seed)
    pixels = np.stack(frames) + rng.normal(0.0, noise, (len(frames), 33, 2))
    image = np.zeros((len(frames), 33, 3))
    image[..., :2] = pixels / [WIDTH, HEIGHT]
    world = np.zeros_like(image)
    world[..., :2] = (pixels - pixels[:, [23, 24]].mean(axis=1, keepdims=True)) / 400.0
    visibility = np.full((len(frames), 33), 0.9)
    visibility[:, 1::2] = 0.85
    return PoseSequence(
        image=image, world=world, visibility=visibility,
        timestamps_ms=np.round(np.arange(len(frames)) * 1000.0 / fps).astype(int), width=WIDTH, height=HEIGHT,
    )


def rep_curve(reps: int, top: float, bottom: float, *, seconds_per_rep: float = 2.5, pause_s: float = 0.5, fps: float = 30.0) -> np.ndarray:
    """Values moving smoothly from top to bottom and back, reps times, with pauses at the top."""
    per_rep = int(seconds_per_rep * fps)
    pause = np.full(int(pause_s * fps), top)
    wave = top + (bottom - top) * 0.5 * (1.0 - np.cos(np.linspace(0.0, 2.0 * np.pi, per_rep)))
    parts = [pause]
    for _ in range(reps):
        parts += [wave, pause]
    return np.concatenate(parts)
