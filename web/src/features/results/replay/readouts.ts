// How the backend's measurements are shown. Display mapping only: no value is computed here.
import type { AnalysisResult, CheckResult, CheckStatus } from "@/api/types";

import { jointIndex, LM, pointAt, type Joint, type Side } from "./frames";

export const SERIES_LABELS: Record<string, string> = {
  knee_angle: "Knee",
  hip_angle: "Hip",
  torso_lean: "Torso lean",
  elbow_angle: "Elbow",
  hip_sag: "Hip line",
  hip_pike: "Hip rise",
  front_knee: "Front knee",
  rear_knee: "Back knee",
  lead_knee: "Knee",
  front_shin: "Front shin",
  body_incline: "Body angle",
  elbow_symmetry: "Elbow difference",
  pelvis_tilt: "Pelvis tilt",
  heel_lift: "Heel lift",
  knee_gap: "Knee gap",
  hip_shift: "Hip shift",
  hip_height: "Hip height",
  shoulder_height: "Shoulder height",
  stance: "Stance",
  knee_tracking: "Knee drift",
  shoulder_stack: "Shoulder over support",
};

const SIDE_VIEW_PRIMARY: Record<string, string> = { squat: "knee_angle", pushup: "elbow_angle", plank: "hip_sag", lunge: "lead_knee" };
const OTHER_VIEW_PRIMARY: Record<string, string> = { squat: "hip_height", pushup: "shoulder_height", plank: "hip_sag", lunge: "hip_height" };

/** Measurements worth offering on the timeline from the side. Each one is a real joint angle or line. */
const TIMELINE_CHOICES: Record<string, string[]> = {
  squat: ["knee_angle", "hip_angle", "torso_lean"],
  pushup: ["elbow_angle", "hip_sag"],
  plank: ["hip_sag", "elbow_angle"],
  lunge: ["lead_knee", "front_knee", "rear_knee", "torso_lean"],
};

export const isSideView = (result: Pick<AnalysisResult, "view">) => result.view.kind === "side";

export function primarySeries(result: AnalysisResult): string {
  return (isSideView(result) ? SIDE_VIEW_PRIMARY : OTHER_VIEW_PRIMARY)[result.exercise] ?? Object.keys(result.series?.series ?? {})[0];
}

export function timelineChoices(result: AnalysisResult): string[] {
  const available = result.series?.series ?? {};
  const wanted = isSideView(result) ? (TIMELINE_CHOICES[result.exercise] ?? []) : [OTHER_VIEW_PRIMARY[result.exercise]];
  return wanted.filter((name) => name in available);
}

/** Which measurement a check is about, so a finding can point at the joint on the replay. */
const CHECK_SERIES: Record<string, string> = {
  squat_depth: "knee_angle",
  squat_lockout: "knee_angle",
  squat_torso: "torso_lean",
  pushup_depth: "elbow_angle",
  pushup_lockout: "elbow_angle",
  pushup_hip_sag: "hip_sag",
  pushup_hip_pike: "hip_sag",
  plank_hip_sag: "hip_sag",
  plank_hip_pike: "hip_sag",
  lunge_depth: "front_knee",
  lunge_rear_knee: "rear_knee",
  lunge_torso: "torso_lean",
};

export const seriesForCheck = (checkId: string): string | undefined => CHECK_SERIES[checkId];

const WORST: Record<CheckStatus, number> = { possible_issue: 3, borderline: 2, good: 1, could_not_assess: 0 };

/** The worst status of the checks about each measurement, to colour its arc. */
export function statusBySeries(checks: CheckResult[]): Map<string, CheckStatus> {
  const statuses = new Map<string, CheckStatus>();
  for (const check of checks) {
    const series = CHECK_SERIES[check.id];
    if (!series) continue;
    const current = statuses.get(series);
    if (!current || WORST[check.status] > WORST[current]) statuses.set(series, check.status);
  }
  return statuses;
}

export type ReadoutShape =
  | { kind: "joint"; a: number; b: number; c: number }
  | { kind: "lean"; top: number; pivot: number }
  | { kind: "line"; start: number; mid: number; end: number };

export interface Readout {
  series: string;
  label: string;
  /** Where to draw it on this frame. Null if it does not apply. */
  shape: (frame: number[]) => ReadoutShape;
}

const jointReadout = (series: string, a: Joint, b: Joint, c: Joint, side: Side): Readout => ({
  series,
  label: SERIES_LABELS[series],
  shape: () => ({ kind: "joint", a: jointIndex(a, side), b: jointIndex(b, side), c: jointIndex(c, side) }),
});

/** The front leg is the one whose knee sits higher in the picture, as the backend defines it. */
const frontSide = (frame: number[]): Side => (pointAt(frame, LM.leftKnee).y <= pointAt(frame, LM.rightKnee).y ? "left" : "right");
const otherSide = (side: Side): Side => (side === "left" ? "right" : "left");

const legReadout = (series: string, pickSide: (frame: number[]) => Side): Readout => ({
  series,
  label: SERIES_LABELS[series],
  shape: (frame) => {
    const side = pickSide(frame);
    return { kind: "joint", a: jointIndex("hip", side), b: jointIndex("knee", side), c: jointIndex("ankle", side) };
  },
});

/** The measurements to draw on the body. Only from the side, where image angles are real joint angles. */
export function readoutsFor(result: Pick<AnalysisResult, "exercise" | "view" | "side">): Readout[] {
  if (!isSideView(result)) return [];
  const side: Side = result.side === "right" ? "right" : "left";
  const lean: Readout = { series: "torso_lean", label: SERIES_LABELS.torso_lean, shape: () => ({ kind: "lean", top: jointIndex("shoulder", side), pivot: jointIndex("hip", side) }) };
  const bodyLine: Readout = { series: "hip_sag", label: SERIES_LABELS.hip_sag, shape: () => ({ kind: "line", start: jointIndex("shoulder", side), mid: jointIndex("hip", side), end: jointIndex("ankle", side) }) };
  switch (result.exercise) {
    case "squat":
      return [jointReadout("knee_angle", "hip", "knee", "ankle", side), lean];
    case "pushup":
      return [jointReadout("elbow_angle", "shoulder", "elbow", "wrist", side), bodyLine];
    case "plank":
      return [bodyLine];
    case "lunge":
      return [legReadout("front_knee", frontSide), legReadout("rear_knee", (frame) => otherSide(frontSide(frame))), lean];
    default:
      return [];
  }
}

/** A photo has no measurement series, but its checks carry measured values. */
export function photoValues(checks: CheckResult[]): Map<string, number> {
  const values = new Map<string, number>();
  for (const check of checks) {
    const series = CHECK_SERIES[check.id];
    if (series && check.value != null && check.unit === "°" && !values.has(series)) values.set(series, check.value);
  }
  return values;
}

export function seriesValueText(series: string, value: number, unit: string | undefined): string {
  if (series === "hip_sag") return `${Math.round(Math.abs(value))}° ${value >= 0 ? "low" : "high"}`;
  if (unit === "deg" || unit === "°") return `${Math.round(value)}°`;
  return value.toFixed(2);
}

export function unitLabel(unit: string | undefined): string {
  if (unit === "deg") return "degrees";
  return unit ?? "";
}
