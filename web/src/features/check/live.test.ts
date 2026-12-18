import { describe, expect, it } from "vitest";

import type { AnalysisResult } from "@/api/types";

import { captureSize, cueText, liveCount, liveStatus, openedCamera, otherCamera } from "./live";

const result = (changes: Partial<AnalysisResult>): AnalysisResult =>
  ({ status: "ok", reasons: [], view: { kind: "side", width_ratio: 0.3, supported: true }, rep_count: 3, hold: null, ...changes }) as AnalysisResult;

describe("live helpers", () => {
  it("sends frames no wider than needed, keeping the camera's shape", () => {
    expect(captureSize(1280, 720)).toEqual({ w: 640, h: 360 });
    expect(captureSize(480, 640)).toEqual({ w: 480, h: 640 });
    expect(captureSize(720, 1280)).toEqual({ w: 360, h: 640 }); // An upright phone
    expect(captureSize(0, 0)).toEqual({ w: 0, h: 0 });
  });

  it("knows which camera opened, so only the front one is mirrored", () => {
    expect(otherCamera("user")).toBe("environment");
    expect(otherCamera("environment")).toBe("user");
    expect(openedCamera("user", "environment", true)).toBe("user"); // The phone had no back camera to give
    expect(openedCamera(undefined, "environment", true)).toBe("environment");
    expect(openedCamera(undefined, "environment", false)).toBe("user"); // A laptop webcam faces the person
  });

  it("waits before judging, then reports the view or the reason it can't judge", () => {
    expect(liveStatus(result({}), 1).judging).toBe(false);
    expect(liveStatus(result({}), 5)).toEqual({ line: "Tracking you from the side.", judging: true });
    expect(liveStatus(result({ view: { kind: "oblique", width_ratio: 0.5, supported: true } }), 5).line).toBe("Tracking you from an in-between angle. Turn fully side-on for the joint checks.");
    const refused = result({ status: "could_not_assess", reasons: ["Your hips, knees and ankles were not clearly visible for much of the clip."] });
    expect(liveStatus(refused, 5)).toEqual({ line: refused.reasons[0], judging: false });
  });

  it("counts only what was judged", () => {
    expect(liveCount(result({ rep_count: 1 }), "reps")).toEqual({ value: "1", unit: "rep" });
    expect(liveCount(result({ status: "could_not_assess", rep_count: 4 }), "reps")).toEqual({ value: "0", unit: "reps" });
    expect(liveCount(result({ hold: { start_ms: 0, end_ms: 9000, duration_s: 9.6, good_form_s: 9 } }), "hold")).toEqual({ value: "9", unit: "s held" });
    expect(liveCount(null, "hold")).toEqual({ value: "0", unit: "s held" });
  });

  it("names the rep a cue belongs to", () => {
    expect(cueText({ check_id: "squat_depth", title: "Squat depth", cue: "Sit a little lower.", rep: 3 })).toBe("Rep 3: Sit a little lower.");
    expect(cueText({ check_id: "plank_hip_sag", title: "Hips", cue: "Lift your hips.", rep: null })).toBe("Lift your hips.");
  });
});
