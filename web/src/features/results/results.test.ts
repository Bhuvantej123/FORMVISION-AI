import { describe, expect, it } from "vitest";

import type { AnalysisResult, CheckResult, CheckStatus } from "@/api/types";

import { pointAt } from "./replay/frames";
import { isSideView, photoValues, primarySeries, readoutsFor, seriesForCheck, seriesValueText, statusBySeries, timelineChoices } from "./replay/readouts";
import { resultHeadline } from "./summary";

const check = (id: string, status: CheckStatus, value: number | null = null): CheckResult => ({ id, status, value, title: id, message: "", cue: "", why: "", unit: "°", evidence_ms: null, reps_assessed: 0, reps_flagged: 0 });

const summary = (checks: CheckResult[], overrides: Partial<AnalysisResult> = {}) =>
  resultHeadline({ checks, media_type: "video", photo_phase: null, exercise_name: "Squat", hold: null, rep_count: 6, view: { kind: "side", supported: true, width_ratio: 0.1 }, ...overrides } as AnalysisResult);

describe("resultHeadline", () => {
  it("counts real findings, with no score and no 'perfect'", () => {
    const text = summary([check("a", "possible_issue"), check("b", "possible_issue"), check("c", "good")]);
    expect(text.lines).toEqual(["6 reps.", "2 things to work on."]);
    expect(text.lines.join(" ")).not.toMatch(/perfect|score|\/10|%/i);
  });

  it("uses the singular correctly", () => {
    expect(summary([check("a", "possible_issue")]).lines[1]).toBe("1 thing to work on.");
    expect(summary([], { rep_count: 1 }).lines[0]).toBe("1 rep.");
  });

  it("never claims more than the angle allowed", () => {
    expect(summary([check("a", "good")]).lines[1]).toBe("Nothing flagged from this angle.");
    expect(summary([check("a", "could_not_assess")]).lines[1]).toBe("No checks could run from this angle.");
  });

  it("states what could not run", () => {
    const text = summary([check("a", "good"), check("b", "could_not_assess")]);
    expect(text.detail).toContain("1 check ran.");
    expect(text.detail).toContain("1 couldn't run");
  });

  it("describes holds and photos as what they are", () => {
    expect(summary([], { hold: { duration_s: 18.4, start_ms: 0, end_ms: 1, good_form_s: 10 }, rep_count: null }).lines[0]).toBe("Held for 18 seconds.");
    const photo = summary([check("a", "good")], { media_type: "photo", rep_count: null });
    expect(photo.lines[0]).toBe("Your squat photo.");
    expect(photo.detail).toContain("Taken from the side");
  });
});

describe("readouts", () => {
  const side = { exercise: "squat", view: { kind: "side" as const, supported: true, width_ratio: 0.1 }, side: "right" };

  it("only draws joint angles from the side, where image angles are real joint angles", () => {
    expect(readoutsFor(side).map((item) => item.series)).toEqual(["knee_angle", "torso_lean"]);
    for (const kind of ["front", "oblique", "unknown"] as const) {
      expect(readoutsFor({ ...side, view: { kind, supported: true, width_ratio: 0.6 } })).toEqual([]);
    }
  });

  it("measures on the near side", () => {
    const frame = new Array(99).fill(0);
    expect(readoutsFor(side)[0].shape(frame)).toEqual({ kind: "joint", a: 24, b: 26, c: 28 });
    expect(readoutsFor({ ...side, side: "left" })[0].shape(frame)).toEqual({ kind: "joint", a: 23, b: 25, c: 27 });
  });

  it("finds the front leg the way the backend defines it: the higher knee", () => {
    const readouts = readoutsFor({ ...side, exercise: "lunge" });
    const frame = new Array(99).fill(0.5);
    frame[25 * 3 + 1] = 0.3; // Left knee higher in the picture.
    frame[26 * 3 + 1] = 0.7;
    expect(pointAt(frame, 25).y).toBe(0.3);
    expect(readouts.find((item) => item.series === "front_knee")?.shape(frame)).toEqual({ kind: "joint", a: 23, b: 25, c: 27 });
    expect(readouts.find((item) => item.series === "rear_knee")?.shape(frame)).toEqual({ kind: "joint", a: 24, b: 26, c: 28 });
  });

  it("offers only meaningful measurements on the timeline", () => {
    const series = { series: { knee_angle: [], hip_angle: [], torso_lean: [], hip_height: [] }, timestamps_ms: [], units: {} };
    const sideResult = { ...side, series } as unknown as AnalysisResult;
    expect(isSideView(sideResult)).toBe(true);
    expect(primarySeries(sideResult)).toBe("knee_angle");
    expect(timelineChoices(sideResult)).toEqual(["knee_angle", "hip_angle", "torso_lean"]);
    const front = { ...sideResult, view: { kind: "front", supported: true, width_ratio: 0.8 } } as AnalysisResult;
    expect(primarySeries(front)).toBe("hip_height");
    expect(timelineChoices(front)).toEqual(["hip_height"]);
  });

  it("colours a joint by its worst check", () => {
    const statuses = statusBySeries([check("squat_depth", "good"), check("squat_lockout", "possible_issue"), check("squat_torso", "borderline"), check("depth_consistency", "possible_issue")]);
    expect(statuses.get("knee_angle")).toBe("possible_issue");
    expect(statuses.get("torso_lean")).toBe("borderline");
    expect(statuses.size).toBe(2);
    expect(seriesForCheck("not_a_check")).toBeUndefined();
  });

  it("takes photo readings only from measured angle checks", () => {
    const values = photoValues([check("squat_depth", "good", 88), check("squat_torso", "could_not_assess", null), { ...check("squat_heels", "good", 0.1), unit: " shin lengths" }]);
    expect(values.get("knee_angle")).toBe(88);
    expect(values.has("torso_lean")).toBe(false);
    expect(values.size).toBe(1);
  });

  it("words the hip line as above or below straight", () => {
    expect(seriesValueText("hip_sag", 6.4, "deg")).toBe("6° low");
    expect(seriesValueText("hip_sag", -3, "deg")).toBe("3° high");
    expect(seriesValueText("knee_angle", 94.6, "deg")).toBe("95°");
  });
});
