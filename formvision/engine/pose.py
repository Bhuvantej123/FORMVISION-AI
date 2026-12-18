"""Pose extraction behind a small interface, so another backend can replace MediaPipe."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

from .landmarks import NUM_LANDMARKS

MODEL_DIR = Path(__file__).resolve().parents[2] / "models"
DEFAULT_MODEL = "full"

ProgressCallback = Callable[[int], None]


@dataclass
class PoseSequence:
    """Landmarks per frame. Frames with no detection hold NaN."""

    image: np.ndarray  # (T, 33, 3): x and y normalised to the frame, z relative
    world: np.ndarray  # (T, 33, 3): metres, origin between the hips
    visibility: np.ndarray  # (T, 33)
    timestamps_ms: np.ndarray  # (T,)
    width: int
    height: int

    @property
    def frame_count(self) -> int:
        return len(self.timestamps_ms)

    @property
    def detected(self) -> np.ndarray:
        return ~np.isnan(self.image[:, 0, 0])

    def pixels(self) -> np.ndarray:
        """x and y in pixels, so angles are not distorted by the frame's aspect ratio."""
        return self.image[:, :, :2] * np.array([self.width, self.height], dtype=float)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            path, image=self.image, world=self.world, visibility=self.visibility,
            timestamps_ms=self.timestamps_ms, size=np.array([self.width, self.height]),
        )

    @classmethod
    def load(cls, path: Path) -> "PoseSequence":
        with np.load(path) as data:
            return cls(
                image=data["image"], world=data["world"], visibility=data["visibility"],
                timestamps_ms=data["timestamps_ms"], width=int(data["size"][0]), height=int(data["size"][1]),
            )


LandmarkRows = tuple[np.ndarray, np.ndarray, np.ndarray]  # image (33, 3), world (33, 3), visibility (33,)


class PoseStream(Protocol):
    """Frames from a live camera, one at a time, with tracking carried from frame to frame."""

    def process(self, rgb: np.ndarray, timestamp_ms: int) -> LandmarkRows: ...

    def close(self) -> None: ...


class PoseBackend(Protocol):
    name: str

    def process_frames(
        self,
        frames: Iterable[tuple[int, int, np.ndarray]],
        *,
        on_progress: ProgressCallback | None = None,
    ) -> PoseSequence: ...

    def process_image(self, rgb: np.ndarray) -> PoseSequence: ...

    def count_people(self, rgb: np.ndarray) -> int: ...

    def open_stream(self) -> PoseStream: ...


def _model_path(variant: str) -> Path:
    path = MODEL_DIR / f"pose_landmarker_{variant}.task"
    if not path.exists():
        raise FileNotFoundError(f"Pose model not found: {path}. Run scripts/download_models.py.")
    return path


class MediaPipeBackend:
    """MediaPipe Pose Landmarker through the Tasks API (CPU)."""

    def __init__(self, variant: str = DEFAULT_MODEL, min_confidence: float = 0.5) -> None:
        self.variant = variant
        self.name = f"mediapipe-{variant}"
        self._model = str(_model_path(variant))
        self._min_confidence = min_confidence

    def _options(self, mode: vision.RunningMode, num_poses: int = 1) -> vision.PoseLandmarkerOptions:
        return vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=self._model),
            running_mode=mode,
            num_poses=num_poses,
            min_pose_detection_confidence=self._min_confidence,
            min_pose_presence_confidence=self._min_confidence,
            min_tracking_confidence=self._min_confidence,
        )

    def process_frames(
        self,
        frames: Iterable[tuple[int, int, np.ndarray]],
        *,
        on_progress: ProgressCallback | None = None,
    ) -> PoseSequence:
        image_rows: list[np.ndarray] = []
        world_rows: list[np.ndarray] = []
        visibility_rows: list[np.ndarray] = []
        timestamps: list[int] = []
        width = height = 0
        with vision.PoseLandmarker.create_from_options(self._options(vision.RunningMode.VIDEO)) as landmarker:
            for index, timestamp_ms, rgb in frames:
                height, width = rgb.shape[:2]
                row = _extract(landmarker.detect_for_video(_to_mp_image(rgb), timestamp_ms))
                image_rows.append(row[0])
                world_rows.append(row[1])
                visibility_rows.append(row[2])
                timestamps.append(timestamp_ms)
                if on_progress is not None:
                    on_progress(index)
        if not timestamps:
            raise ValueError("No frames were supplied to the pose backend.")
        return PoseSequence(
            image=np.stack(image_rows), world=np.stack(world_rows), visibility=np.stack(visibility_rows),
            timestamps_ms=np.asarray(timestamps), width=width, height=height,
        )

    def process_image(self, rgb: np.ndarray) -> PoseSequence:
        height, width = rgb.shape[:2]
        with vision.PoseLandmarker.create_from_options(self._options(vision.RunningMode.IMAGE)) as landmarker:
            row = _extract(landmarker.detect(_to_mp_image(rgb)))
        return PoseSequence(
            image=row[0][None], world=row[1][None], visibility=row[2][None],
            timestamps_ms=np.zeros(1, dtype=int), width=width, height=height,
        )

    def count_people(self, rgb: np.ndarray) -> int:
        """Count people large enough to be confused with the subject, ignoring distant bystanders."""
        options = self._options(vision.RunningMode.IMAGE, num_poses=4)
        with vision.PoseLandmarker.create_from_options(options) as landmarker:
            result = landmarker.detect(_to_mp_image(rgb))
        if not result.pose_landmarks:
            return 0
        sizes = [max(lm.y for lm in pose) - min(lm.y for lm in pose) for pose in result.pose_landmarks]
        return sum(size >= 0.5 * max(sizes) for size in sizes)

    def open_stream(self) -> PoseStream:
        """One landmarker kept open for a live session. Timestamps must increase."""
        return _MediaPipeStream(self._options(vision.RunningMode.VIDEO))


class _MediaPipeStream:
    def __init__(self, options: vision.PoseLandmarkerOptions) -> None:
        self._landmarker = vision.PoseLandmarker.create_from_options(options)

    def process(self, rgb: np.ndarray, timestamp_ms: int) -> LandmarkRows:
        return _extract(self._landmarker.detect_for_video(_to_mp_image(rgb), int(timestamp_ms)))

    def close(self) -> None:
        self._landmarker.close()


def _to_mp_image(rgb: np.ndarray) -> mp.Image:
    """Wrap a frame for MediaPipe.

    Decoded frames can have padded rows at some widths (854 px, for example). mp.Image
    ignores that padding and sees a garbled picture, so detection silently finds nobody.
    """
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))


def _extract(result) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    image = np.full((NUM_LANDMARKS, 3), np.nan)
    world = np.full((NUM_LANDMARKS, 3), np.nan)
    visibility = np.zeros(NUM_LANDMARKS)
    if result.pose_landmarks:
        for i, lm in enumerate(result.pose_landmarks[0]):
            image[i] = lm.x, lm.y, lm.z
            visibility[i] = lm.visibility if lm.visibility is not None else 0.0
        for i, lm in enumerate(result.pose_world_landmarks[0]):
            world[i] = lm.x, lm.y, lm.z
    return image, world, visibility


def file_digest(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()[:24]


def cached_pose(
    video_path: Path,
    frames_factory: Callable[[], Iterable[tuple[int, int, np.ndarray]]],
    backend: PoseBackend,
    cache_dir: Path,
    *,
    on_progress: ProgressCallback | None = None,
) -> PoseSequence:
    """Pose is the slow step and rarely changes, so results are reused per file and model."""
    cache_file = cache_dir / f"{file_digest(video_path)}-{backend.name}.npz"
    if cache_file.exists():
        return PoseSequence.load(cache_file)
    sequence = backend.process_frames(frames_factory(), on_progress=on_progress)
    sequence.save(cache_file)
    return sequence
