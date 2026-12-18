"""Live camera sessions. One at a time, because there is one camera and one person.

No video is kept: each frame is decoded, turned into landmarks and dropped. A session that stops
sending frames is closed after a short idle time, which releases its pose model.
"""

from __future__ import annotations

import io
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, UnidentifiedImageError

from formvision.engine.live import LiveSession, LiveSessionClosed
from formvision.engine.pose import PoseBackend
from formvision.schemas import AnalysisResult, LiveUpdate
from formvision.store import Store


class LiveSessionMissing(Exception):
    pass


class FrameUnreadable(Exception):
    pass


@dataclass
class _Entry:
    session: LiveSession
    profile_id: int | None
    lock: threading.Lock = field(default_factory=threading.Lock)
    last_seen: float = field(default_factory=time.monotonic)


class LiveManager:
    def __init__(self, store: Store, backend_factory: Callable[[], PoseBackend], *, idle_s: float = 60.0) -> None:
        self._store = store
        self._backend_factory = backend_factory
        self._backend: PoseBackend | None = None
        self._idle_s = idle_s
        self._sessions: dict[str, _Entry] = {}
        self._lock = threading.Lock()

    def start(self, exercise: str, profile_id: int | None) -> tuple[str, LiveSession]:
        with self._lock:
            if self._backend is None:
                self._backend = self._backend_factory()
            backend = self._backend
            old = list(self._sessions)
        for session_id in old:  # A new session takes the camera from any earlier one.
            self.discard(session_id)
        session = LiveSession(exercise, backend)
        session_id = uuid.uuid4().hex
        with self._lock:
            self._sessions[session_id] = _Entry(session, profile_id)
        return session_id, session

    def frame(self, session_id: str, data: bytes, timestamp_ms: int) -> LiveUpdate:
        entry = self._entry(session_id)
        rgb = _decode(data)
        with entry.lock:
            entry.last_seen = time.monotonic()
            return entry.session.add_frame(rgb, timestamp_ms)

    def finish(self, session_id: str) -> tuple[AnalysisResult, int | None]:
        entry = self._entry(session_id)
        with entry.lock:
            try:
                result = entry.session.finish()
            finally:
                with self._lock:
                    self._sessions.pop(session_id, None)
        analysis_id = None
        if entry.profile_id is not None:
            try:
                analysis_id = self._store.save_analysis(entry.profile_id, result)
            except sqlite3.IntegrityError:  # The profile was deleted during the set, so respect that.
                analysis_id = None
        return result, analysis_id

    def discard(self, session_id: str) -> bool:
        with self._lock:
            entry = self._sessions.pop(session_id, None)
        if entry is None:
            return False
        with entry.lock:
            entry.session.close()
        return True

    def shutdown(self) -> None:
        with self._lock:
            ids = list(self._sessions)
        for session_id in ids:
            self.discard(session_id)

    def _entry(self, session_id: str) -> _Entry:
        self._close_idle()
        with self._lock:
            entry = self._sessions.get(session_id)
        if entry is None:
            raise LiveSessionMissing
        return entry

    def _close_idle(self) -> None:
        now = time.monotonic()
        with self._lock:
            idle = [k for k, e in self._sessions.items() if now - e.last_seen > self._idle_s]
        for session_id in idle:
            self.discard(session_id)


def _decode(data: bytes) -> np.ndarray:
    try:
        with Image.open(io.BytesIO(data)) as image:
            return np.asarray(image.convert("RGB"))
    except (UnidentifiedImageError, OSError) as error:
        raise FrameUnreadable from error


__all__ = ["LiveManager", "LiveSessionClosed", "LiveSessionMissing", "FrameUnreadable"]
