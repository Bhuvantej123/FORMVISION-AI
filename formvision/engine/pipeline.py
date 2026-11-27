"""Run a full analysis: media, pose, quality gates, measurements, reps, checks, result."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np

from ..schemas import (
    AnalysisResult,
    CheckResult,
    ConsistencyInfo,
    HoldInfo,
    PoseTrack,
    QualityInfo,
    RepInfo,
    SeriesData,
    ViewInfo,
)
from .exercises import get_exercise
from .exercises.base import ExerciseSpec, Metric, PoseContext, Series
from .landmarks import BODY_LANDMARKS, LM, SKELETON_EDGES
from .media import VideoInfo, iter_frames, load_image, normalise_video
from .pose import MediaPipeBackend, PoseBackend, PoseSequence, cached_pose, file_digest
from .reps import Rep, count_reps
from .rules import CheckRule, Sample, evaluate_rule, load_common_rules, load_rules, rank_feedback, unassessable
from .signals import CleanPose, clean_pose
from .view import ViewResult, detect_view

MIN_DURATION_S = 2.0
MAX_DURATION_S = 180.0
MIN_TRACKED_SHARE = 0.6
MIN_VISIBLE_SHARE = 0.5
MIN_VISIBILITY = 0.5
MIN_BODY_SHARE = 0.25  # Shoulder-to-ankle length along the limbs, as a share of the frame's short side
MIN_BODY_PIXELS = 80.0
MIN_HOLD_S = 2.0
_PHASE_WINDOW_S = 0.1
_TOP_WINDOW_S = 0.33
_PEOPLE_SAMPLES = 3
_MAX_SHIN_SCALE_CHANGE = 2.0
_JUMP_WINDOW_S = 0.2
_MAX_HIP_JUMP_SHINS = 1.5

ProgressCallback = Callable[[str, float], None]  # Stage name, fraction complete


def _no_progress(stage: str, fraction: float) -> None:
    pass


# ---------------------------------------------------------------- quality gates


def _people_in_clip(backend: PoseBackend, info: VideoInfo) -> int:
    picks = {int(i) for i in np.linspace(0, info.frame_count - 1, _PEOPLE_SAMPLES + 2)[1:-1]}
    counts = [backend.count_people(rgb) for i, _, rgb in iter_frames(info.path) if i in picks]
    return int(np.median(counts)) if counts else 0


def _visibility_problem(ctx: PoseContext, spec: ExerciseSpec, mask: np.ndarray) -> str | None:
    """Name any required body part that is hidden or out of frame for much of the clip."""
    pose = ctx.pose
    for requirement in spec.requirements:
        seen = ctx.confidence(*requirement.landmarks)[mask] >= MIN_VISIBILITY
        for name in requirement.landmarks:
            point = ctx.point(name)[mask]
            with np.errstate(invalid="ignore"):
                seen &= (point[:, 0] >= 0) & (point[:, 0] <= pose.width) & (point[:, 1] >= 0) & (point[:, 1] <= pose.height)
        if seen.mean() < MIN_VISIBLE_SHARE:
            return f"Your {requirement.label} were not clearly visible for much of the clip."
    return None


def _body_too_small(pose: CleanPose) -> bool:
    """Measure along the limbs from shoulder to ankle, which does not shrink when crouching."""
    xy = pose.xy[pose.detected]
    if len(xy) == 0:
        return True
    lengths = []
    for side in ("LEFT", "RIGHT"):
        chain = [LM[f"{side}_{name}"] for name in ("SHOULDER", "HIP", "KNEE", "ANKLE")]
        lengths.append(np.linalg.norm(np.diff(xy[:, chain], axis=1), axis=2).sum(axis=1))
    body = float(np.nanmedian(np.max(lengths, axis=0)))
    return body < MIN_BODY_SHARE * min(pose.width, pose.height) or body < MIN_BODY_PIXELS


def _camera_changes(pose: CleanPose) -> bool:
    """Detect zooms and cuts, which break every measurement that assumes a fixed camera.

    Shin length barely changes with movement, so a large change means the camera moved closer.
    A hip jump faster than a person can move means the shot changed.
    """
    xy = pose.xy
    shins = np.column_stack((
        np.linalg.norm(xy[:, LM.LEFT_KNEE] - xy[:, LM.LEFT_ANKLE], axis=1),
        np.linalg.norm(xy[:, LM.RIGHT_KNEE] - xy[:, LM.RIGHT_ANKLE], axis=1),
    ))
    shin = np.max(shins, axis=1)
    shin = shin[np.isfinite(shin)]
    if len(shin) < 2:
        return False
    low, high = np.percentile(shin, [5, 95])
    if low <= 0 or high / low > _MAX_SHIN_SCALE_CHANGE:
        return True
    step = max(1, int(round(_JUMP_WINDOW_S * pose.fps)))
    hips = (xy[:, LM.LEFT_HIP] + xy[:, LM.RIGHT_HIP]) / 2
    jumps = np.linalg.norm(hips[step:] - hips[:-step], axis=1)
    return bool(np.nansum(jumps > _MAX_HIP_JUMP_SHINS * np.median(shin)) > 0)


# ---------------------------------------------------------------- metrics


def _window(metric: Metric, rep: Rep | None, hold: tuple[int, int] | None, pose: CleanPose) -> np.ndarray:
    pad = int(round(_PHASE_WINDOW_S * pose.fps))
    last = pose.frame_count - 1
    if metric.phase == "hold" and hold is not None:
        return np.arange(hold[0], hold[1] + 1)
    if rep is None:
        return np.empty(0, dtype=int)
    if metric.phase == "bottom":
        return np.arange(max(0, rep.bottom - pad), min(last, rep.bottom + pad) + 1)
    if metric.phase == "top":
        return _top_frames(rep, pose)
    return np.arange(rep.start, rep.end + 1)


def _top_frames(rep: Rep, pose: CleanPose) -> np.ndarray:
    """Frames around each end of a rep. Rep boundaries sit just below the true top of the movement."""
    pad = int(round(_TOP_WINDOW_S * pose.fps))
    last = pose.frame_count - 1
    before = np.arange(max(0, rep.start - pad), min(last, rep.start + pad) + 1)
    after = np.arange(max(0, rep.end - pad), min(last, rep.end + pad) + 1)
    return np.concatenate((before, after))


def _aggregate(values: np.ndarray, how: str) -> float:
    if not np.isfinite(values).any():
        return float("nan")
    return float({
        "min": np.nanmin, "max": np.nanmax, "median": np.nanmedian,
        "p90": lambda v: np.nanpercentile(v, 90),
    }[how](values))


def _sample(metric: Metric, series: Series, frames: np.ndarray, pose: CleanPose) -> Sample:
    if len(frames) == 0:
        return Sample(float("nan"), 0.0)
    values = series.values[frames]
    value = _aggregate(values, metric.agg)
    if np.isfinite(values).any():
        # Evidence is the frame nearest the reported value.
        nearest = frames[int(np.nanargmin(np.abs(values - value)))]
    else:
        nearest = frames[len(frames) // 2]
    return Sample(value, float(np.mean(series.confidence[frames])), int(pose.timestamps_ms[nearest]))


def _rep_infos(spec: ExerciseSpec, reps: list[Rep], series: dict[str, Series], rom_series: str | None, pose: CleanPose, per_metric: dict[str, list[Sample]]) -> list[RepInfo]:
    infos = []
    for i, rep in enumerate(reps):
        rom = None
        if rom_series is not None:
            values = series[rom_series].values
            top = np.nanmax(values[_top_frames(rep, pose)])
            rom = round(float(top - np.nanmin(values[rep.start:rep.end + 1])), 1)
        infos.append(RepInfo(
            index=i + 1,
            start_ms=int(pose.timestamps_ms[rep.start]),
            bottom_ms=int(pose.timestamps_ms[rep.bottom]),
            end_ms=int(pose.timestamps_ms[rep.end]),
            duration_s=round((rep.end - rep.start) / pose.fps, 2),
            down_s=round((rep.bottom - rep.start) / pose.fps, 2),
            up_s=round((rep.end - rep.bottom) / pose.fps, 2),
            range_of_motion_deg=rom,
            metrics={m: (round(s[i].value, 2) if np.isfinite(s[i].value) else None) for m, s in per_metric.items()},
        ))
    return infos


def _consistency(reps: list[Rep], signal: np.ndarray, pose: CleanPose) -> ConsistencyInfo | None:
    """Compare the person's reps with each other. This needs no expert reference."""
    if len(reps) < 3:
        return None
    depths = np.array([signal[rep.bottom] for rep in reps])
    durations = np.array([(rep.end - rep.start) / pose.fps for rep in reps])
    third = max(1, len(reps) // 3)
    return ConsistencyInfo(
        reps_compared=len(reps),
        depth_spread=round(float(np.nanmax(depths) - np.nanmin(depths)), 3),
        tempo_variation=round(float(np.std(durations) / np.mean(durations)), 3),
        depth_fade=round(float(np.nanmean(depths[-third:]) - np.nanmean(depths[:third])), 3),
    )


def _common_checks(consistency: ConsistencyInfo | None, rep_count: int, view: str) -> tuple[list[CheckResult], tuple[CheckRule, ...]]:
    """Movement-pattern checks shared by all rep exercises, judged once across the whole clip."""
    rules = load_common_rules()
    results = []
    for rule in rules:
        if consistency is None or rep_count < rule.min_reps:
            results.append(unassessable(rule, f"This needs at least {rule.min_reps} repetitions to judge."))
            continue
        result = evaluate_rule(rule, [Sample(getattr(consistency, rule.metric), 1.0)], view)
        result.reps_assessed = rep_count
        results.append(result)
    return results, rules


# ---------------------------------------------------------------- hold


def _longest_run(mask: np.ndarray) -> tuple[int, int] | None:
    edges = np.flatnonzero(np.diff(np.concatenate(([0], mask.astype(int), [0]))))
    if len(edges) == 0:
        return None
    starts, stops = edges[::2], edges[1::2]
    longest = int(np.argmax(stops - starts))
    return int(starts[longest]), int(stops[longest]) - 1


def _bridge_mask(mask: np.ndarray, max_gap: int) -> np.ndarray:
    """Ignore brief drop-outs so one noisy moment does not split a hold in two."""
    bridged = mask.copy()
    edges = np.flatnonzero(np.diff(np.concatenate(([1], mask.astype(int), [1]))))
    for start, stop in zip(edges[::2], edges[1::2]):
        if stop - start <= max_gap and start > 0 and stop < len(mask):
            bridged[start:stop] = True
    return bridged


# ---------------------------------------------------------------- result assembly


def _series_payload(series: dict[str, Series], pose: CleanPose) -> SeriesData:
    payload, units = {}, {}
    for name, item in series.items():
        payload[name] = [None if not np.isfinite(v) else round(float(v), 3) for v in item.values]
        units[name] = item.unit
    return SeriesData(timestamps_ms=[int(t) for t in pose.timestamps_ms], series=payload, units=units)


def pose_track(sequence: PoseSequence, pose: CleanPose) -> PoseTrack:
    frames: list[list[float] | None] = []
    scale = np.array([pose.width, pose.height], dtype=float)
    normalised = pose.xy / scale
    for t in range(pose.frame_count):
        if np.isnan(normalised[t, 0, 0]):
            frames.append(None)
        else:
            row = np.column_stack((normalised[t], pose.visibility[t]))
            frames.append([round(float(v), 4) for v in row.ravel()])
    return PoseTrack(edges=list(SKELETON_EDGES), fps=pose.fps, frames=frames)


def _guidance(spec: ExerciseSpec) -> list[str]:
    return [spec.camera_guide]


def _blocked(spec: ExerciseSpec, media: str, status: str, reason: str, view: ViewResult, quality: QualityInfo, side: str | None, model: str, supported: bool = False) -> AnalysisResult:
    return AnalysisResult(
        exercise=spec.id, exercise_name=spec.name, media_type=media, status=status,
        reasons=[reason], guidance=_guidance(spec),
        view=ViewInfo(kind=view.kind, width_ratio=view.width_ratio, supported=supported),
        side=side, quality=quality, pose_model=model,
    )


def _quality(pose: CleanPose, people: int | None) -> QualityInfo:
    detected = pose.detected
    visibility = float(pose.visibility[detected][:, list(BODY_LANDMARKS)].mean()) if detected.any() else 0.0
    return QualityInfo(
        tracked_share=round(float(detected.mean()), 3),
        mean_visibility=round(visibility, 3),
        people_detected=people,
        duration_s=round(pose.frame_count / pose.fps, 2) if pose.fps else 0.0,
        fps=round(pose.fps, 2),
        frame_count=pose.frame_count,
        width=pose.width,
        height=pose.height,
    )


def analyse_pose(spec: ExerciseSpec, sequence: PoseSequence, *, people: int | None, model: str) -> AnalysisResult:
    """Analyse an already-extracted pose sequence. Separate from media so it can be tested."""
    pose = clean_pose(sequence)
    quality = _quality(pose, people)
    unknown = ViewResult("unknown", None)

    if quality.duration_s < MIN_DURATION_S:
        return _blocked(spec, "video", "could_not_assess", f"The clip is too short. It needs at least {MIN_DURATION_S:.0f} seconds.", unknown, quality, None, model)
    if quality.tracked_share < MIN_TRACKED_SHARE:
        return _blocked(spec, "video", "could_not_assess", "A person could not be tracked for most of the clip.", unknown, quality, None, model)
    if people is not None and people > 1:
        return _blocked(spec, "video", "could_not_assess", "More than one person is in frame, so the app cannot be sure who to assess.", unknown, quality, None, model)
    if _body_too_small(pose):
        return _blocked(spec, "video", "could_not_assess", "The person is too small in the frame to measure reliably.", unknown, quality, None, model)
    if _camera_changes(pose):
        return _blocked(spec, "video", "could_not_assess", "The camera zooms, moves or cuts between shots. Measurements need one steady shot.", unknown, quality, None, model)

    ctx = PoseContext(pose)
    view = detect_view(pose)
    supported = view.kind in spec.views
    view_notes: list[str] = []
    if view.kind == "oblique":
        # Reps and timing survive an in-between angle. Joint-angle checks do not, and report that.
        view_notes.append(f"The camera is at an in-between angle, so joint angles are distorted and most form checks could not run. {spec.camera_guide}")
    elif not supported:
        return _blocked(spec, "video", "could_not_assess", f"{spec.name} cannot be assessed from a {view.kind} view.", view, quality, ctx.side, model)

    series = spec.build_series(ctx, view.kind)
    active = spec.active_mask(ctx, series)
    active_frames = active if active is not None else pose.detected
    problem = _visibility_problem(ctx, spec, active_frames if active_frames.any() else pose.detected)
    if problem:
        return _blocked(spec, "video", "could_not_assess", problem, view, quality, ctx.side, model, supported=True)

    result_args = dict(
        exercise=spec.id, exercise_name=spec.name, media_type="video", view=ViewInfo(kind=view.kind, width_ratio=view.width_ratio, supported=supported),
        side=ctx.side, quality=quality, pose_model=model, series=_series_payload(series, pose),
    )

    if spec.mode == "hold":
        return _analyse_hold(spec, ctx, series, view, active, result_args, view_notes)
    return _analyse_reps(spec, ctx, series, view, active, result_args, view_notes)


def _analyse_reps(spec, ctx, series, view, active, result_args, view_notes) -> AnalysisResult:
    pose = ctx.pose
    signal = spec.rep_signal(ctx, series, view.kind)
    values = signal.values.copy()
    if active is not None:
        values[~active] = np.nan
    counted = count_reps(values, pose.fps, min_range=signal.min_range)

    reason = spec.plausibility(ctx, series, counted.reps, view.kind)
    if reason:
        return AnalysisResult(status="unsupported_movement", reasons=[reason], guidance=[f"Check that you selected the right exercise. {spec.camera_guide}"], **{**result_args, "series": None})
    if not counted.reps:
        return AnalysisResult(status="could_not_assess", rep_count=0, rep_count_confidence="none", reasons=["No clear repetitions were found in this clip."], guidance=[f"Record at least 3 full repetitions. {spec.camera_guide}"], **result_args)

    per_metric = {
        metric.id: [_sample(metric, series[metric.series], _window(metric, rep, None, pose), pose) for rep in counted.reps]
        for metric in spec.metrics
    }
    rules = load_rules(spec.id)
    checks = [evaluate_rule(rule, per_metric[rule.metric], view.kind) for rule in rules]
    consistency = _consistency(counted.reps, values, pose)
    common, common_rules = _common_checks(consistency, len(counted.reps), view.kind)
    checks += common
    by_id = {rule.id: rule for rule in (*rules, *common_rules)}
    reasons = list(view_notes)
    if counted.confidence == "low":
        reasons.append("Two counting methods disagreed, so treat the rep count as approximate.")
    return AnalysisResult(
        status="ok",
        rep_count=len(counted.reps),
        rep_count_confidence=counted.confidence,
        reps=_rep_infos(spec, counted.reps, series, signal.rom_series, pose, per_metric),
        consistency=consistency,
        checks=checks,
        top_feedback=rank_feedback(checks, by_id),
        reasons=reasons,
        **result_args,
    )


def _analyse_hold(spec, ctx, series, view, active, result_args, view_notes) -> AnalysisResult:
    pose = ctx.pose
    reason = spec.plausibility(ctx, series, [], view.kind)
    if reason:
        return AnalysisResult(status="unsupported_movement", reasons=[reason], guidance=[f"Check that you selected the right exercise. {spec.camera_guide}"], **{**result_args, "series": None})
    run = _longest_run(_bridge_mask(active, int(pose.fps)))
    duration = (run[1] - run[0]) / pose.fps if run else 0.0
    if run is None or duration < MIN_HOLD_S:
        return AnalysisResult(status="could_not_assess", reasons=[f"No steady {spec.name.lower()} hold of at least {MIN_HOLD_S:.0f} seconds was found."], guidance=[spec.camera_guide], **result_args)

    rules = load_rules(spec.id)
    checks = []
    for rule in rules:
        metric = next(m for m in spec.metrics if m.id == rule.metric)
        checks.append(evaluate_rule(rule, [_sample(metric, series[metric.series], _window(metric, None, run, pose), pose)], view.kind))

    # Time in good form uses the same hip-line limits as the sag and pike checks, and exists only
    # when both of those checks could run: from an oblique view the hip line is not measurable.
    limits = {rule.metric: rule.good for rule in rules}
    hip_line_judged = all(c.status != "could_not_assess" for c, r in zip(checks, rules) if r.metric in ("hip_sag_hold", "hip_pike_hold"))
    good_form_s = None
    if hip_line_judged:
        sag, pike = series["hip_sag"].values[run[0]:run[1] + 1], series["hip_pike"].values[run[0]:run[1] + 1]
        in_form = (sag <= limits["hip_sag_hold"]) & (pike <= limits["hip_pike_hold"])
        good_form_s = round(float(in_form.mean()) * duration, 1)
    return AnalysisResult(
        status="ok",
        hold=HoldInfo(
            start_ms=int(pose.timestamps_ms[run[0]]), end_ms=int(pose.timestamps_ms[run[1]]),
            duration_s=round(duration, 1), good_form_s=good_form_s,
        ),
        checks=checks,
        reasons=list(view_notes),
        top_feedback=rank_feedback(checks, {rule.id: rule for rule in rules}),
        **result_args,
    )


# ---------------------------------------------------------------- public entry points


def analyse_video(
    source: str | Path,
    exercise_id: str,
    *,
    work_dir: str | Path = "data/work",
    backend: PoseBackend | None = None,
    on_progress: ProgressCallback = _no_progress,
    include_track: bool = False,
) -> tuple[AnalysisResult, Path]:
    """Analyse a video. Returns the result and the path of the standard, playable copy."""
    spec = get_exercise(exercise_id)
    backend = backend or MediaPipeBackend()
    work_dir = Path(work_dir)
    on_progress("Preparing video", 0.0)
    info = normalise_video(source, work_dir / "videos" / f"{file_digest(source)}.mp4", max_duration_s=MAX_DURATION_S)
    on_progress("Finding your body position", 0.05)
    sequence = cached_pose(
        info.path, lambda: iter_frames(info.path), backend, work_dir / "pose",
        on_progress=lambda i: on_progress("Finding your body position", 0.05 + 0.85 * i / max(1, info.frame_count)),
    )
    on_progress("Checking your form", 0.92)
    result = analyse_pose(spec, sequence, people=_people_in_clip(backend, info), model=backend.name)
    if info.duration_s >= MAX_DURATION_S - 0.1:
        result.reasons.append(f"Only the first {MAX_DURATION_S / 60:.0f} minutes of this video were analysed.")
    if include_track and result.status != "could_not_assess":
        result.pose_track = pose_track(sequence, clean_pose(sequence))
    on_progress("Done", 1.0)
    return result, info.path


def analyse_photo(source: str | Path, exercise_id: str, *, backend: PoseBackend | None = None, include_track: bool = False) -> AnalysisResult:
    """Assess a single moment. Only position checks valid for the phase shown are applied."""
    spec = get_exercise(exercise_id)
    backend = backend or MediaPipeBackend()
    rgb = load_image(source)
    sequence = backend.process_image(rgb)
    result = analyse_photo_pose(spec, sequence, people=backend.count_people(rgb), model=backend.name)
    if include_track and result.status != "could_not_assess":
        result.pose_track = pose_track(sequence, clean_pose(sequence))
    return result


def analyse_photo_pose(spec: ExerciseSpec, sequence: PoseSequence, *, people: int | None, model: str) -> AnalysisResult:
    pose = clean_pose(sequence)
    quality = _quality(pose, people)
    unknown = ViewResult("unknown", None)
    blocked = lambda reason, view=unknown, side=None, supported=False: _blocked(spec, "photo", "could_not_assess", reason, view, quality, side, model, supported)  # noqa: E731

    if not pose.detected.any():
        return blocked("No person could be found in this photo.")
    if people is not None and people > 1:
        return blocked("More than one person is in this photo, so the app cannot be sure who to assess.")
    if _body_too_small(pose):
        return blocked("The person is too small in the photo to measure reliably.")

    ctx = PoseContext(pose)
    view = detect_view(pose)
    if view.kind == "oblique":
        return blocked("The camera is at an in-between angle, where joint angles are distorted.", view, ctx.side)
    if view.kind not in spec.views:
        return blocked(f"{spec.name} cannot be assessed from a {view.kind} view.", view, ctx.side)

    series = spec.build_series(ctx, view.kind)
    problem = _visibility_problem(ctx, spec, np.ones(1, dtype=bool))
    if problem:
        return blocked(problem.replace("for much of the clip", "in this photo"), view, ctx.side, True)
    reason = spec.plausibility(ctx, series, [], view.kind)
    if reason:
        reason = reason.replace("for most of the clip", "in this photo")
        return _blocked(spec, "photo", "unsupported_movement", reason, view, quality, ctx.side, model, True)

    phase = spec.photo_phase(ctx, series, view.kind)
    frame = np.zeros(1, dtype=int)
    checks: list[CheckResult] = []
    rules = load_rules(spec.id)
    for rule in rules:
        metric = next(m for m in spec.metrics if m.id == rule.metric)
        if metric.phase in ("bottom", "top", "hold") and metric.phase != phase:
            checks.append(CheckResult(
                id=rule.id, title=rule.title, status="could_not_assess", unit=rule.unit, why=rule.why,
                message=f"This photo does not show the {metric.phase} of the movement, so this cannot be judged from it.",
            ))
            continue
        samples = [_sample(metric, series[metric.series], frame, pose)] if metric.photo else []
        checks.append(evaluate_rule(rule, samples, view.kind, photo=True))
    return AnalysisResult(
        exercise=spec.id, exercise_name=spec.name, media_type="photo", status="ok",
        view=ViewInfo(kind=view.kind, width_ratio=view.width_ratio, supported=True), side=ctx.side, quality=quality,
        photo_phase=phase, checks=checks, top_feedback=rank_feedback(checks, {r.id: r for r in rules}), pose_model=model,
    )
