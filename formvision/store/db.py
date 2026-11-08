"""SQLite storage. Each call opens its own connection, so it is safe from Flask worker threads.

Videos are never stored here. An analysis keeps its measurements and check results only.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import numpy as np

from ..schemas import AnalysisResult
from ..trainer.models import Plan, Profile, StoredAnalysis, StoredWorkout, WorkoutEntry, WorkoutLog

SCHEMA_VERSION = 1
_SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    data TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    data TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    performed_on TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS workout_entries (
    id INTEGER PRIMARY KEY,
    workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
    exercise_id TEXT NOT NULL,
    unit TEXT NOT NULL,
    amounts TEXT NOT NULL,
    target_sets INTEGER NOT NULL,
    target_low INTEGER NOT NULL,
    target_high INTEGER NOT NULL,
    effort TEXT NOT NULL,
    pain INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    created_on TEXT NOT NULL,
    exercise TEXT NOT NULL,
    media_type TEXT NOT NULL,
    status TEXT NOT NULL,
    view TEXT NOT NULL,
    rep_count INTEGER,
    hold_seconds REAL,
    good_form_seconds REAL,
    mean_rom_deg REAL,
    checks TEXT NOT NULL,
    result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS variation_overrides (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    pattern TEXT NOT NULL,
    exercise_id TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (profile_id, pattern)
);
CREATE INDEX IF NOT EXISTS idx_workouts_profile ON workouts(profile_id, performed_on);
CREATE INDEX IF NOT EXISTS idx_analyses_profile ON analyses(profile_id, exercise);
"""


class DuplicateProfile(ValueError):
    pass


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(_SCHEMA)
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    # ------------------------------------------------------------ profiles

    def create_profile(self, name: str, profile: Profile) -> int:
        try:
            with self._connect() as connection:
                return connection.execute("INSERT INTO profiles (name, data) VALUES (?, ?)", (name, profile.model_dump_json())).lastrowid
        except sqlite3.IntegrityError as exc:
            raise DuplicateProfile(f"A profile named {name} already exists.") from exc

    def update_profile(self, profile_id: int, profile: Profile) -> None:
        with self._connect() as connection:
            connection.execute("UPDATE profiles SET data = ? WHERE id = ?", (profile.model_dump_json(), profile_id))

    def list_profiles(self) -> list[tuple[int, str]]:
        with self._connect() as connection:
            return [(row["id"], row["name"]) for row in connection.execute("SELECT id, name FROM profiles ORDER BY name")]

    def get_profile(self, profile_id: int) -> Profile | None:
        with self._connect() as connection:
            row = connection.execute("SELECT data FROM profiles WHERE id = ?", (profile_id,)).fetchone()
        return Profile.model_validate_json(row["data"]) if row else None

    def delete_profile(self, profile_id: int) -> None:
        """Delete a person and everything stored about them."""
        with self._connect() as connection:
            connection.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))

    # ------------------------------------------------------------ plans

    def save_plan(self, profile_id: int, plan: Plan) -> int:
        with self._connect() as connection:
            return connection.execute("INSERT INTO plans (profile_id, data) VALUES (?, ?)", (profile_id, plan.model_dump_json())).lastrowid

    def latest_plan(self, profile_id: int) -> Plan | None:
        with self._connect() as connection:
            row = connection.execute("SELECT data FROM plans WHERE profile_id = ? ORDER BY id DESC LIMIT 1", (profile_id,)).fetchone()
        return Plan.model_validate_json(row["data"]) if row else None

    # ------------------------------------------------------------ variations accepted by the user

    def set_override(self, profile_id: int, pattern: str, exercise_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO variation_overrides (profile_id, pattern, exercise_id) VALUES (?, ?, ?) "
                "ON CONFLICT(profile_id, pattern) DO UPDATE SET exercise_id = excluded.exercise_id, updated_at = datetime('now')",
                (profile_id, pattern, exercise_id),
            )

    def overrides(self, profile_id: int) -> dict[str, str]:
        with self._connect() as connection:
            rows = connection.execute("SELECT pattern, exercise_id FROM variation_overrides WHERE profile_id = ?", (profile_id,))
            return {row["pattern"]: row["exercise_id"] for row in rows}

    # ------------------------------------------------------------ workouts

    def log_workout(self, profile_id: int, log: WorkoutLog) -> int:
        with self._connect() as connection:
            workout_id = connection.execute(
                "INSERT INTO workouts (profile_id, performed_on, notes) VALUES (?, ?, ?)",
                (profile_id, log.performed_on.isoformat(), log.notes),
            ).lastrowid
            connection.executemany(
                "INSERT INTO workout_entries (workout_id, exercise_id, unit, amounts, target_sets, target_low, target_high, effort, pain) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (workout_id, e.exercise_id, e.unit, json.dumps(e.amounts), e.target_sets, e.target_low, e.target_high, e.effort, int(e.pain))
                    for e in log.entries
                ],
            )
        return workout_id

    def workouts(self, profile_id: int) -> list[StoredWorkout]:
        with self._connect() as connection:
            workouts = connection.execute(
                "SELECT id, performed_on, notes FROM workouts WHERE profile_id = ? ORDER BY performed_on, id", (profile_id,)
            ).fetchall()
            results = []
            for workout in workouts:
                entries = connection.execute("SELECT * FROM workout_entries WHERE workout_id = ? ORDER BY id", (workout["id"],)).fetchall()
                results.append(StoredWorkout(
                    id=workout["id"], performed_on=date.fromisoformat(workout["performed_on"]), notes=workout["notes"],
                    entries=[
                        WorkoutEntry(
                            exercise_id=e["exercise_id"], unit=e["unit"], amounts=json.loads(e["amounts"]),
                            target_sets=e["target_sets"], target_low=e["target_low"], target_high=e["target_high"],
                            effort=e["effort"], pain=bool(e["pain"]),
                        )
                        for e in entries
                    ],
                ))
        return results

    def delete_workout(self, profile_id: int, workout_id: int) -> bool:
        """Remove a logged workout, for correcting mistakes. Returns False if it was not found."""
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM workouts WHERE id = ? AND profile_id = ?", (workout_id, profile_id))
            return cursor.rowcount > 0

    # ------------------------------------------------------------ analyses

    def get_analysis_result(self, profile_id: int, analysis_id: int) -> AnalysisResult | None:
        """The saved result for one analysis. Per-frame data is not kept, so it holds none."""
        with self._connect() as connection:
            row = connection.execute("SELECT result FROM analyses WHERE id = ? AND profile_id = ?", (analysis_id, profile_id)).fetchone()
        return AnalysisResult.model_validate_json(row["result"]) if row else None

    def save_analysis(self, profile_id: int, result: AnalysisResult, created_on: date | None = None) -> int:
        """Keep measurements and check results. Bulky per-frame data is left out."""
        roms = [r.range_of_motion_deg for r in result.reps if r.range_of_motion_deg is not None]
        with self._connect() as connection:
            return connection.execute(
                "INSERT INTO analyses (profile_id, created_on, exercise, media_type, status, view, rep_count, hold_seconds, "
                "good_form_seconds, mean_rom_deg, checks, result) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    profile_id, (created_on or date.today()).isoformat(), result.exercise, result.media_type, result.status,
                    result.view.kind, result.rep_count, result.hold.duration_s if result.hold else None,
                    result.hold.good_form_s if result.hold else None, float(np.mean(roms)) if roms else None,
                    json.dumps({c.id: c.status for c in result.checks}),
                    result.model_dump_json(exclude={"series", "pose_track"}),
                ),
            ).lastrowid

    def analyses(self, profile_id: int) -> list[StoredAnalysis]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM analyses WHERE profile_id = ? ORDER BY created_on, id", (profile_id,)).fetchall()
        return [
            StoredAnalysis(
                id=row["id"], created_on=date.fromisoformat(row["created_on"]), exercise=row["exercise"],
                media_type=row["media_type"], status=row["status"], view=row["view"], rep_count=row["rep_count"],
                hold_seconds=row["hold_seconds"], good_form_seconds=row["good_form_seconds"],
                mean_rom_deg=row["mean_rom_deg"], checks=json.loads(row["checks"]),
            )
            for row in rows
        ]
